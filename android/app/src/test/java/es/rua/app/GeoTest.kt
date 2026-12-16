package es.rua.app

import org.junit.Assert.assertEquals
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
}
