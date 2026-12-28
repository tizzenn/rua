package es.rua.app

import android.Manifest
import android.app.NotificationChannel
import android.app.NotificationManager
import android.content.Context
import android.content.pm.PackageManager
import android.os.Build
import androidx.core.content.ContextCompat
import androidx.work.Constraints
import androidx.work.CoroutineWorker
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.ExistingWorkPolicy
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.NetworkType
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import org.json.JSONObject
import java.util.concurrent.TimeUnit

object RuaNotifications {
    const val CHANNEL_ID = "rua_new_activities"
    private const val WORK_NAME = "rua-periodic-sync"

    fun schedule(context: Context, enabled: Boolean) {
        val manager = WorkManager.getInstance(context)
        if (!enabled) {
            manager.cancelUniqueWork(WORK_NAME)
            return
        }
        val constraints = Constraints.Builder().setRequiredNetworkType(NetworkType.CONNECTED).build()
        val request = PeriodicWorkRequestBuilder<RuaSyncWorker>(6, TimeUnit.HOURS)
            .setConstraints(constraints).build()
        manager.enqueueUniquePeriodicWork(WORK_NAME, ExistingPeriodicWorkPolicy.UPDATE, request)
    }

    fun checkNow(context: Context) {
        val request = OneTimeWorkRequestBuilder<RuaSyncWorker>()
            .setConstraints(Constraints.Builder().setRequiredNetworkType(NetworkType.CONNECTED).build())
            .build()
        WorkManager.getInstance(context).enqueueUniqueWork("rua-immediate-sync", ExistingWorkPolicy.KEEP, request)
    }

    fun channel(context: Context) {
        if (Build.VERSION.SDK_INT >= 26) {
            val channel = NotificationChannel(CHANNEL_ID, "Nuevas actividades", NotificationManager.IMPORTANCE_DEFAULT)
            channel.description = "Avisos de nuevas actividades y cambios de estado en Rúa"
            context.getSystemService(NotificationManager::class.java).createNotificationChannel(channel)
        }
    }

    fun hasPermission(context: Context): Boolean = Build.VERSION.SDK_INT < 33 ||
        ContextCompat.checkSelfPermission(context, Manifest.permission.POST_NOTIFICATIONS) == PackageManager.PERMISSION_GRANTED
}

class RuaSyncWorker(context: Context, params: WorkerParameters) : CoroutineWorker(context, params) {
    override suspend fun doWork(): Result {
        val prefs = applicationContext.getSharedPreferences("rua", Context.MODE_PRIVATE)
        if (!prefs.getBoolean("notifications_enabled", false) || !RuaNotifications.hasPermission(applicationContext)) {
            // No consumimos novedades mientras Android no permite mostrarlas.
            return Result.success()
        }
        val base = prefs.getString("server_url", "")?.takeIf { it.isNotBlank() } ?: return Result.failure()
        return try {
            val activities = RuaApi.activities(base)
            val currentStates = activities.associate { Activities.key(it) to Activities.statusFingerprint(it) }
            val rawStates = prefs.getString("known_activity_states", null)
            val previousStates = rawStates?.let(::decodeStates)

            // Primera ejecución y migración desde la antigua lista de IDs: establecer una línea base silenciosa.
            if (!prefs.getBoolean("baseline_initialized", false) || previousStates == null) {
                prefs.edit()
                    .putString("known_activity_states", encodeStates(currentStates))
                    .putBoolean("baseline_initialized", true)
                    .putStringSet("known_activity_ids", currentStates.keys)
                    .apply()
                return Result.success()
            }

            val interests = Interests(
                categories = prefs.getStringSet("interest_categories", emptySet()).orEmpty().toSet(),
                municipalities = prefs.getStringSet("interest_municipalities", emptySet()).orEmpty().toSet(),
                followedArtists = prefs.getStringSet("interest_artists", emptySet()).orEmpty().toSet(),
                musicStyles = prefs.getStringSet("interest_music_styles", emptySet()).orEmpty().toSet()
            )
            val onlyInterests = prefs.getBoolean("only_interests", false)
            val cityFilter = prefs.getString("filter_city", "Todas") ?: "Todas"
            val categoryFilter = prefs.getString("filter_category", "Todas") ?: "Todas"
            val hiddenIds = prefs.getStringSet("hidden_activity_ids", emptySet()).orEmpty()
            val anchorLat = prefs.getString("anchor_lat", null)?.toDoubleOrNull()
            val anchorLon = prefs.getString("anchor_lon", null)?.toDoubleOrNull()
            val radius = prefs.getFloat("radius_km", 25f).toDouble()
            // Los avisos reproducen la lista principal: filtros rápidos, radio, intereses
            // solo cuando están configurados como filtro excluyente y fichas no ocultadas.
            val notices = Activities.notices(activities.filterNot { Activities.key(it) in hiddenIds }, previousStates, Interests()).filter { notice ->
                val activity = notice.activity
                (cityFilter == "Todas" || activity.municipality.equals(cityFilter, true)) &&
                    (categoryFilter == "Todas" || activity.categories.any { it.equals(categoryFilter, true) }) &&
                    (!onlyInterests || interests.matches(activity)) &&
                    (anchorLat == null || anchorLon == null || Geo.withinRadius(activity.latitude, activity.longitude, anchorLat, anchorLon, radius))
            }

            // El permiso puede revocarse mientras se descarga la agenda. En ese caso no avanzamos el estado.
            if (!RuaNotifications.hasPermission(applicationContext)) return Result.success()

            if (notices.isNotEmpty()) {
                RuaNotifications.channel(applicationContext)
                val manager = applicationContext.getSystemService(NotificationManager::class.java)
                val first = notices.take(3)
                val lines = first.map { notice ->
                    val activity = notice.activity
                    if (notice.statusChanged) {
                        val state = activity.status.ifBlank { "desconocido" }
                        "Estado actualizado: ${activity.title} — $state"
                    } else {
                        "Nueva: ${activity.title} (${activity.municipality})"
                    }
                }
                val text = lines.joinToString(" · ")
                val changedCount = notices.count { it.statusChanged }
                val newCount = notices.size - changedCount
                val title = when {
                    newCount > 0 && changedCount > 0 -> "${notices.size} novedades en Rúa"
                    changedCount > 0 -> if (changedCount == 1) "Cambio de estado en Rúa" else "$changedCount cambios en Rúa"
                    else -> if (newCount == 1) "Nueva actividad en Rúa" else "$newCount novedades en Rúa"
                }
                val notification = androidx.core.app.NotificationCompat.Builder(applicationContext, RuaNotifications.CHANNEL_ID)
                    .setSmallIcon(android.R.drawable.ic_dialog_info)
                    .setContentTitle(title)
                    .setContentText(text)
                    .setStyle(androidx.core.app.NotificationCompat.BigTextStyle().bigText(text))
                    .setAutoCancel(true)
                    .build()
                manager.notify(1001, notification)
            }

            // Conserva estados de actividades que hayan desaparecido temporalmente; limita el historial.
            val merged = previousStates + currentStates
            val retained = if (merged.size > 3000) currentStates else merged
            prefs.edit()
                .putString("known_activity_states", encodeStates(retained))
                .putStringSet("known_activity_ids", retained.keys)
                .apply()
            Result.success()
        } catch (_: Exception) {
            Result.retry()
        }
    }

    private fun decodeStates(raw: String): Map<String, String>? = runCatching {
        val json = JSONObject(raw)
        buildMap {
            val keys = json.keys()
            while (keys.hasNext()) {
                val key = keys.next()
                put(key, json.optString(key, "unknown"))
            }
        }
    }.getOrNull()

    private fun encodeStates(states: Map<String, String>): String =
        JSONObject().apply { states.forEach { (key, value) -> put(key, value) } }.toString()
}
