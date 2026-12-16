package es.rua.app

import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import android.location.Geocoder
import android.location.Location
import android.location.LocationListener
import android.location.LocationManager
import android.os.Handler
import android.os.Looper
import androidx.core.content.ContextCompat
import java.util.Locale

data class GeoAnchor(val label: String, val latitude: Double, val longitude: Double)

internal const val MAX_LAST_LOCATION_AGE_MS = 15 * 60 * 1000L
internal const val LOCATION_REQUEST_TIMEOUT_MS = 15 * 1000L

internal fun isRecentLocation(locationTimeMillis: Long, nowMillis: Long): Boolean {
    val age = nowMillis - locationTimeMillis
    return age in 0..MAX_LAST_LOCATION_AGE_MS
}

/** Coarse-only permission must never select GPS, which requires fine location. */
internal fun allowedLocationProviders(fine: Boolean, available: List<String>): List<String> {
    val preferred = if (fine) {
        listOf(LocationManager.GPS_PROVIDER, LocationManager.NETWORK_PROVIDER)
    } else {
        listOf(LocationManager.NETWORK_PROVIDER)
    }
    return preferred.filter { it in available }
}

object Geo {
    fun distanceKm(aLat: Double?, aLon: Double?, bLat: Double, bLon: Double): Double? {
        if (aLat == null || aLon == null) return null
        if (!aLat.isFinite() || !aLon.isFinite() || !bLat.isFinite() || !bLon.isFinite()) return null
        if (aLat !in -90.0..90.0 || bLat !in -90.0..90.0 || aLon !in -180.0..180.0 || bLon !in -180.0..180.0) return null
        val earthKm = 6371.0088
        val dLat = Math.toRadians(bLat - aLat)
        val dLon = Math.toRadians(bLon - aLon)
        val x = kotlin.math.sin(dLat / 2).let { it * it } +
            kotlin.math.cos(Math.toRadians(aLat)) * kotlin.math.cos(Math.toRadians(bLat)) *
            kotlin.math.sin(dLon / 2).let { it * it }
        // Clamp floating-point round-off at antipodal points to keep sqrt(1 - x) valid.
        val bounded = x.coerceIn(0.0, 1.0)
        return earthKm * 2 * kotlin.math.atan2(kotlin.math.sqrt(bounded), kotlin.math.sqrt(1 - bounded))
    }

    /** Unknown distance (missing/invalid event coordinates) does not hide an activity. */
    fun withinRadius(aLat: Double?, aLon: Double?, bLat: Double, bLon: Double, radiusKm: Double): Boolean =
        distanceKm(aLat, aLon, bLat, bLon)?.let { it <= radiusKm } ?: true

    @Suppress("DEPRECATION")
    fun geocode(context: Context, municipality: String): GeoAnchor? {
        if (!Geocoder.isPresent()) return null
        val results = Geocoder(context, Locale.getDefault()).getFromLocationName(municipality, 3)
        val point = results?.firstOrNull() ?: return null
        return GeoAnchor(municipality, point.latitude, point.longitude)
    }

    /**
     * Uses a cached fix only when it is at most 15 minutes old. Otherwise asks
     * every permitted provider for a single fresh fix and completes with null
     * after 15 seconds. The shared completion path removes all listeners and
     * notifies the caller at most once.
     */
    @Suppress("MissingPermission", "DEPRECATION")
    fun currentLocation(context: Context, onResult: (Location?) -> Unit) {
        val fine = ContextCompat.checkSelfPermission(context, Manifest.permission.ACCESS_FINE_LOCATION) == PackageManager.PERMISSION_GRANTED
        val coarse = ContextCompat.checkSelfPermission(context, Manifest.permission.ACCESS_COARSE_LOCATION) == PackageManager.PERMISSION_GRANTED
        if (!fine && !coarse) {
            onResult(null)
            return
        }

        val manager = context.getSystemService(Context.LOCATION_SERVICE) as LocationManager
        val providers = runCatching { manager.getProviders(true) }.getOrDefault(emptyList())
        val permittedProviders = allowedLocationProviders(fine, providers)
        val now = System.currentTimeMillis()
        val recent = permittedProviders.mapNotNull { provider ->
            runCatching { manager.getLastKnownLocation(provider) }.getOrNull()
        }.filter { isRecentLocation(it.time, now) }.maxByOrNull { it.time }

        if (recent != null) {
            onResult(recent)
            return
        }
        if (permittedProviders.isEmpty()) {
            onResult(null)
            return
        }

        val handler = Handler(Looper.getMainLooper())
        var completed = false
        var listener: LocationListener? = null
        fun finish(location: Location?) {
            if (completed) return
            completed = true
            handler.removeCallbacksAndMessages(null)
            listener?.let { runCatching { manager.removeUpdates(it) } }
            onResult(location)
        }

        listener = object : LocationListener {
            override fun onLocationChanged(location: Location) {
                finish(location)
            }
        }

        handler.postDelayed({ finish(null) }, LOCATION_REQUEST_TIMEOUT_MS)
        var requested = 0
        permittedProviders.forEach { provider ->
            runCatching {
                manager.requestSingleUpdate(provider, listener!!, Looper.getMainLooper())
                requested++
            }
        }
        if (requested == 0) finish(null)
    }
}
