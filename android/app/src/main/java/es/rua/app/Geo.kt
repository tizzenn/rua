package es.rua.app

import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import android.location.Geocoder
import android.location.Location
import android.location.LocationListener
import android.location.LocationManager
import android.os.Looper
import androidx.core.content.ContextCompat
import java.util.Locale

data class GeoAnchor(val label: String, val latitude: Double, val longitude: Double)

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
        return earthKm * 2 * kotlin.math.atan2(kotlin.math.sqrt(x), kotlin.math.sqrt(1 - x))
    }

    @Suppress("DEPRECATION")
    fun geocode(context: Context, municipality: String): GeoAnchor? {
        if (!Geocoder.isPresent()) return null
        val results = Geocoder(context, Locale.getDefault()).getFromLocationName(municipality, 3)
        val point = results?.firstOrNull() ?: return null
        return GeoAnchor(municipality, point.latitude, point.longitude)
    }

    @Suppress("MissingPermission", "DEPRECATION")
    fun currentLocation(context: Context, onResult: (Location?) -> Unit) {
        val fine = ContextCompat.checkSelfPermission(context, Manifest.permission.ACCESS_FINE_LOCATION) == PackageManager.PERMISSION_GRANTED
        val coarse = ContextCompat.checkSelfPermission(context, Manifest.permission.ACCESS_COARSE_LOCATION) == PackageManager.PERMISSION_GRANTED
        if (!fine && !coarse) {
            onResult(null)
            return
        }
        val manager = context.getSystemService(Context.LOCATION_SERVICE) as LocationManager
        val providers = manager.getProviders(true)
        val last = providers.mapNotNull { provider -> runCatching { manager.getLastKnownLocation(provider) }.getOrNull() }
            .maxByOrNull { it.time }
        if (last != null) {
            onResult(last)
            return
        }
        val provider = providers.firstOrNull { it == LocationManager.NETWORK_PROVIDER } ?: providers.firstOrNull()
        if (provider == null) {
            onResult(null)
            return
        }
        val listener = object : LocationListener {
            override fun onLocationChanged(location: Location) {
                manager.removeUpdates(this)
                onResult(location)
            }
        }
        runCatching { manager.requestSingleUpdate(provider, listener, Looper.getMainLooper()) }
            .onFailure { onResult(null) }
    }
}
