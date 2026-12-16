package es.rua.app

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class GeoTest {
    @Test fun distanceIsZeroAtSamePoint() {
        assertEquals(0.0, Geo.distanceKm(42.0, -8.0, 42.0, -8.0)!!, 0.0001)
    }

    @Test fun distanceUsesGreatCircleDistance() {
        val km = Geo.distanceKm(42.2406, -8.7207, 42.3400, -7.8646)!!
        assertTrue(km in 70.0..75.0)
    }

    @Test fun missingOrInvalidCoordinatesAreUnknown() {
        assertNull(Geo.distanceKm(null, -8.0, 42.0, -8.0))
        assertNull(Geo.distanceKm(100.0, -8.0, 42.0, -8.0))
        assertNull(Geo.distanceKm(42.0, 200.0, 42.0, -8.0))
    }

    @Test fun unknownEventDistanceDoesNotHideTheActivity() {
        assertTrue(Geo.withinRadius(null, null, 42.0, -8.0, 25.0))
        assertTrue(Geo.withinRadius(42.0, -8.0, 42.0, -8.0, 25.0))
        assertFalse(Geo.withinRadius(40.0, -8.0, 42.0, -8.0, 25.0))
    }

    @Test fun coarseLocationNeverSelectsGpsProvider() {
        val available = listOf(android.location.LocationManager.GPS_PROVIDER, android.location.LocationManager.NETWORK_PROVIDER)
        assertEquals(listOf(android.location.LocationManager.NETWORK_PROVIDER), allowedLocationProviders(false, available))
    }

    @Test fun fineLocationPrefersGpsAndCanFallBackToNetwork() {
        val available = listOf(android.location.LocationManager.NETWORK_PROVIDER, android.location.LocationManager.GPS_PROVIDER)
        assertEquals(listOf(android.location.LocationManager.GPS_PROVIDER, android.location.LocationManager.NETWORK_PROVIDER),
            allowedLocationProviders(true, available))
        assertEquals(listOf(android.location.LocationManager.NETWORK_PROVIDER),
            allowedLocationProviders(true, listOf(android.location.LocationManager.NETWORK_PROVIDER)))
    }

    @Test fun cachedLocationIsAcceptedOnlyWhenAtMostFifteenMinutesOld() {
        val now = 1_000_000L
        assertTrue(isRecentLocation(now, now))
        assertTrue(isRecentLocation(now - MAX_LAST_LOCATION_AGE_MS, now))
        assertFalse(isRecentLocation(now - MAX_LAST_LOCATION_AGE_MS - 1, now))
        assertFalse(isRecentLocation(now + 1, now))
    }
}
