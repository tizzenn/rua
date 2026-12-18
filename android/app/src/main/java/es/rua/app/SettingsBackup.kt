package es.rua.app

import android.content.SharedPreferences
import org.json.JSONArray
import org.json.JSONObject
import java.time.Instant

/**
 * Backup portable des ajustes elegidos por la persona.
 *
 * No incluye historial de avisos, IDs ya vistos, estado de sincronización ni permisos:
 * esos datos son propios de la instalación y no deben migrarse entre dispositivos.
 */
data class ImportedRuaSettings(
    val serverUrl: String,
    val notifications: Boolean,
    val filterCity: String,
    val filterCategory: String,
    val radiusKm: Float,
    val anchorCity: String,
    val anchorMode: String,
    val anchorLat: String?,
    val anchorLon: String?,
    val anchorLabel: String,
    val categories: Set<String>,
    val municipalities: Set<String>,
    val followedArtists: Set<String>,
    val musicStyles: Set<String>,
    val onlyInterests: Boolean,
    val preserveServerUrl: Boolean = false,
    val includesNotifications: Boolean = true,
    val migrationNotice: String? = null,
    val favoritesOnly: Boolean = false
)

object RuaSettingsBackup {
    private const val VERSION = 3
    private const val PRIVATE_INSTANCE_FORMAT = "es.rua.private-instance"
    private const val FAVORITES_FORMAT = "es.rua.favorites"

    fun export(prefs: SharedPreferences): String {
        val json = JSONObject()
            .put("format", "es.rua.settings")
            .put("version", VERSION)
            .put("exported_at", Instant.now().toString())
            .put("settings", JSONObject()
                .put("server_url", prefs.getString("server_url", "") ?: "")
                .put("notifications_enabled", prefs.getBoolean("notifications_enabled", false))
                .put("filter_city", prefs.getString("filter_city", "Todas") ?: "Todas")
                .put("filter_category", prefs.getString("filter_category", "Todas") ?: "Todas")
                .put("radius_km", prefs.getFloat("radius_km", 25f).toDouble())
                .put("anchor_city", prefs.getString("anchor_city", "") ?: "")
                .put("anchor_mode", prefs.getString("anchor_mode", "city") ?: "city")
                .putNullable("anchor_lat", prefs.getString("anchor_lat", null))
                .putNullable("anchor_lon", prefs.getString("anchor_lon", null))
                .put("anchor_label", prefs.getString("anchor_label", "") ?: "")
                .put("interest_categories", JSONArray())
                .put("interest_municipalities", JSONArray())
                .put("followed_artists", JSONArray(prefs.getStringSet("interest_artists", emptySet()).orEmpty().sorted()))
                .put("music_styles", JSONArray(prefs.getStringSet("interest_music_styles", emptySet()).orEmpty().sorted()))
                .put("only_interests", prefs.getBoolean("only_interests", false)))
        return json.toString(2)
    }

    fun exportFavorites(artists: Set<String>): String = JSONObject()
        .put("format", FAVORITES_FORMAT)
        .put("version", 1)
        .put("artists", JSONArray(artists.map(String::trim).filter(String::isNotEmpty).distinctBy { it.lowercase(java.util.Locale.ROOT) }.sorted()))
        .toString(2)

    /** Parseo y validación completos antes de tocar SharedPreferences. */
    fun parse(source: String): ImportedRuaSettings {
        require(source.length <= 1_000_000) { "El archivo de ajustes es demasiado grande." }
        val root = JSONObject(source)
        if (root.optString("format") == FAVORITES_FORMAT) return parseFavorites(root)
        if (root.optString("format") == PRIVATE_INSTANCE_FORMAT) return parsePrivateInstance(root)
        require(root.optString("format") == "es.rua.settings") { "Este archivo no es una copia de ajustes de Rúa." }
        val version = root.optInt("version", -1)
        require(version in 1..VERSION) { "Versión de copia no compatible." }
        val s = root.getJSONObject("settings")
        val rawUrl = s.optString("server_url", "").trim()
        val url = if (rawUrl.isEmpty()) "" else runCatching {
            RuaApi.normalizeBaseUrl(rawUrl)
        }.getOrElse { throw IllegalArgumentException("La URL de la agenda debe ser HTTPS y tener un servidor válido.") }
        val radius = s.optDouble("radius_km", 25.0)
        require(radius.isFinite() && radius in 1.0..250.0) { "El radio debe estar entre 1 y 250 km." }
        val mode = s.optString("anchor_mode", "city")
        require(mode == "city" || mode == "current") { "Modo de ubicación no válido." }
        val lat = s.nullableString("anchor_lat")
        val lon = s.nullableString("anchor_lon")
        if (lat != null || lon != null) {
            require(lat != null && lon != null) { "La copia contiene coordenadas incompletas." }
            val latitude = lat.toDoubleOrNull()
            val longitude = lon.toDoubleOrNull()
            require(latitude != null && longitude != null && latitude in -90.0..90.0 && longitude in -180.0..180.0) {
                "Las coordenadas de la ubicación no son válidas."
            }
        }
        val categories = s.getJSONArray("interest_categories").toStringSet()
        val municipalities = emptySet<String>()
        val artists = (s.optJSONArray("followed_artists") ?: JSONArray()).toStringSet()
        val styles = if (version >= 3) (s.optJSONArray("music_styles") ?: JSONArray()).toStringSet() else emptySet()
        require(categories.size <= 500 && artists.size <= 500 && styles.size <= MusicStyles.all.size) { "La copia contiene demasiados intereses." }
        require(categories.all { it.isNotBlank() && it.length <= 200 } &&
            artists.all { it.isNotBlank() && it.length <= 200 } &&
            styles.all { id -> MusicStyles.all.any { it.id == id } }) {
            "Hay intereses no válidos en la copia."
        }
        return ImportedRuaSettings(
            serverUrl = url,
            notifications = s.optBoolean("notifications_enabled", false),
            filterCity = s.optString("filter_city", "Todas"),
            filterCategory = s.optString("filter_category", "Todas"),
            radiusKm = radius.toFloat(),
            anchorCity = s.optString("anchor_city", ""),
            anchorMode = mode,
            anchorLat = lat,
            anchorLon = lon,
            anchorLabel = s.optString("anchor_label", ""),
            categories = emptySet(),
            municipalities = municipalities,
            followedArtists = artists,
            musicStyles = styles,
            onlyInterests = s.optBoolean("only_interests", false) && (styles.isNotEmpty() || artists.isNotEmpty())
        )
    }


    private fun parseFavorites(root: JSONObject): ImportedRuaSettings {
        require(root.optInt("version", -1) == 1) { "Versión de lista de favoritos no compatible." }
        val raw = root.optJSONArray("artists") ?: throw IllegalArgumentException("La lista no contiene el campo de artistas.")
        require(raw.length() <= 500) { "La lista contiene demasiados artistas (máximo 500)." }
        val names = (0 until raw.length()).map { index ->
            val value = raw.opt(index)
            require(value is String) { "Todos los favoritos deben ser nombres de texto." }
            value.trim().also {
                require(it.isNotEmpty() && it.length <= 200) { "Hay un nombre vacío o demasiado largo en la lista." }
            }
        }.distinctBy { it.lowercase(java.util.Locale.ROOT) }.toSet()
        return ImportedRuaSettings(
            serverUrl = "",
            notifications = false,
            filterCity = "Todas",
            filterCategory = "Todas",
            radiusKm = 25f,
            anchorCity = "",
            anchorMode = "city",
            anchorLat = null,
            anchorLon = null,
            anchorLabel = "",
            categories = emptySet(),
            municipalities = emptySet(),
            followedArtists = names,
            musicStyles = emptySet(),
            onlyInterests = false,
            preserveServerUrl = true,
            includesNotifications = false,
            favoritesOnly = true
        )
    }

    /**
     * Importación de transición desde la copia privada del motor servidor.
     * Android tiene un único centro/radio y no implementa temporadas ni modos avanzados:
     * se restaura el primer ancla y se conserva el archivo original para una restauración completa.
     */
    private fun parsePrivateInstance(root: JSONObject): ImportedRuaSettings {
        require(root.optInt("version", -1) == 1) { "Versión de perfil privado no compatible." }
        val instance = root.optJSONObject("instance") ?: throw IllegalArgumentException("Falta la configuración de instancia.")
        val profile = root.optJSONObject("profile") ?: throw IllegalArgumentException("Falta el perfil privado.")
        fun arrayStrings(value: org.json.JSONArray?): Set<String> =
            value?.let { (0 until it.length()).mapNotNull { i -> it.optString(i).trim().takeIf(String::isNotEmpty) }.toSet() } ?: emptySet()

        val categories = arrayStrings(profile.optJSONArray("highlight")) +
            arrayStrings(profile.optJSONArray("notify")) +
            (profile.optJSONObject("interests")?.let { obj ->
                buildSet { val keys = obj.keys(); while (keys.hasNext()) add(keys.next()) }
            } ?: emptySet())
        val artists = buildSet {
            val followed = profile.optJSONArray("follow") ?: org.json.JSONArray()
            for (i in 0 until followed.length()) {
                when (val item = followed.opt(i)) {
                    is String -> item.trim().takeIf(String::isNotEmpty)?.let(::add)
                    is JSONObject -> {
                        item.optString("name").trim().takeIf(String::isNotEmpty)?.let(::add)
                        val aliases = item.optJSONArray("aliases") ?: org.json.JSONArray()
                        for (j in 0 until aliases.length()) aliases.optString(j).trim().takeIf(String::isNotEmpty)?.let(::add)
                    }
                }
            }
        }
        require(categories.size <= 500 && artists.size <= 500 &&
            categories.all { it.length <= 200 } && artists.all { it.length <= 200 }) {
            "El perfil privado contiene demasiados intereses o nombres demasiado largos."
        }

        val styles = if (categories.any { it.equals("rap", true) || it.equals("hip-hop", true) }) setOf("rap_hiphop") else emptySet()
        val anchors = profile.optJSONObject("reach")?.optJSONArray("anchors")
        val firstAnchor = anchors?.optJSONObject(0)
        val place = firstAnchor?.optString("place")?.trim().orEmpty()
            .ifBlank { instance.optJSONArray("municipalities")?.optString(0)?.trim().orEmpty() }
        val radius = firstAnchor?.optDouble("km", instance.optDouble("default_radius_km", 25.0))
            ?: instance.optDouble("default_radius_km", 25.0)
        require(radius.isFinite() && radius in 1.0..250.0) {
            "El primer radio del perfil privado debe estar entre 1 y 250 km para Android."
        }
        val only = !profile.optBoolean("show_others", true) && (categories.isNotEmpty() || artists.isNotEmpty())
        return ImportedRuaSettings(
            serverUrl = "",
            notifications = false,
            filterCity = "Todas",
            filterCategory = "Todas",
            radiusKm = radius.toFloat(),
            anchorCity = place,
            anchorMode = "city",
            anchorLat = null,
            anchorLon = null,
            anchorLabel = place,
            categories = emptySet(),
            municipalities = emptySet(),
            followedArtists = artists,
            musicStyles = styles,
            onlyInterests = only && (styles.isNotEmpty() || artists.isNotEmpty()),
            preserveServerUrl = true,
            includesNotifications = false,
            migrationNotice = "Se ha importado el perfil privado del servidor. Android usa un solo centro y radio: se ha restaurado el primero. Conserva el JSON original para recuperar también los demás centros, temporadas y modos avanzados."
        )
    }

    fun apply(prefs: SharedPreferences, value: ImportedRuaSettings) {
        prefs.edit()
            .putString("server_url", value.serverUrl)
            .putBoolean("notifications_enabled", value.notifications)
            .putString("filter_city", value.filterCity)
            .putString("filter_category", value.filterCategory)
            .putFloat("radius_km", value.radiusKm)
            .putString("anchor_city", value.anchorCity)
            .putString("anchor_mode", value.anchorMode)
            .putString("anchor_label", value.anchorLabel)
            .putStringSet("interest_categories", emptySet())
            .putStringSet("interest_municipalities", emptySet())
            .putStringSet("interest_artists", value.followedArtists)
            .putStringSet("interest_music_styles", value.musicStyles)
            .putBoolean("only_interests", value.onlyInterests)
            .putBoolean("interests_initialized", true)
            .apply {
                if (value.anchorLat == null || value.anchorLon == null) {
                    remove("anchor_lat"); remove("anchor_lon")
                } else {
                    putString("anchor_lat", value.anchorLat); putString("anchor_lon", value.anchorLon)
                }
            }
            .commit()
            .also { check(it) { "No se pudieron guardar los ajustes importados." } }
    }

    private fun JSONObject.putNullable(key: String, value: String?): JSONObject =
        put(key, value?.let { it } ?: org.json.JSONObject.NULL)

    private fun JSONObject.nullableString(key: String): String? =
        if (!has(key) || isNull(key)) null else getString(key)

    private fun JSONArray.toStringSet(): Set<String> =
        (0 until length()).map { getString(it) }.toSet()
}
