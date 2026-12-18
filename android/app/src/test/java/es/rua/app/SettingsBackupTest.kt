package es.rua.app

import org.json.JSONObject
import org.junit.Assert.*
import org.junit.Test

class SettingsBackupTest {
    private fun backup(settings: JSONObject = JSONObject(), version: Int = 3): String =
        JSONObject().put("format", "es.rua.settings").put("version", version)
            .put("settings", settings).toString()

    private fun validSettings(): JSONObject = JSONObject()
        .put("server_url", "https://example.org")
        .put("notifications_enabled", true)
        .put("filter_city", "Ourense")
        .put("filter_category", "rap")
        .put("radius_km", 42.5)
        .put("anchor_city", "Ourense")
        .put("anchor_mode", "city")
        .put("anchor_lat", "42.3358")
        .put("anchor_lon", "-7.8639")
        .put("anchor_label", "Ourense")
        .put("interest_categories", org.json.JSONArray(listOf("rap", "rock")))
        .put("interest_municipalities", org.json.JSONArray(listOf("Ourense", "Vigo")))
        .put("followed_artists", org.json.JSONArray(listOf("Hard GZ", "Los Niños del Caminito")))
        .put("music_styles", org.json.JSONArray(listOf("rap_hiphop", "rock")))
        .put("only_interests", true)

    @Test fun importsFavoritesListWithoutChangingOtherSettings() {
        val json = JSONObject().put("format", "es.rua.favorites").put("version", 1)
            .put("artists", org.json.JSONArray(listOf("  Cris Brawler ", "Kaze", "cris brawler", "Hijos de la Ruina")))
        val result = RuaSettingsBackup.parse(json.toString())
        assertTrue(result.favoritesOnly)
        assertTrue(result.preserveServerUrl)
        assertFalse(result.includesNotifications)
        assertEquals(setOf("Cris Brawler", "Kaze", "Hijos de la Ruina"), result.followedArtists)
        assertTrue(result.musicStyles.isEmpty())
    }

    @Test fun exportsFavoritesInPortableFormat() {
        val exported = JSONObject(RuaSettingsBackup.exportFavorites(setOf("Kaze", "Hard GZ")))
        assertEquals("es.rua.favorites", exported.getString("format"))
        assertEquals(1, exported.getInt("version"))
        assertEquals(setOf("Hard GZ", "Kaze"), (0 until exported.getJSONArray("artists").length())
            .map { exported.getJSONArray("artists").getString(it) }.toSet())
    }

    @Test fun rejectsInvalidFavoritesFiles() {
        val wrongVersion = JSONObject().put("format", "es.rua.favorites").put("version", 2)
            .put("artists", org.json.JSONArray(listOf("Kaze")))
        assertThrows(IllegalArgumentException::class.java) { RuaSettingsBackup.parse(wrongVersion.toString()) }
        val blankName = JSONObject().put("format", "es.rua.favorites").put("version", 1)
            .put("artists", org.json.JSONArray(listOf(" ")))
        assertThrows(IllegalArgumentException::class.java) { RuaSettingsBackup.parse(blankName.toString()) }
        val nonString = JSONObject().put("format", "es.rua.favorites").put("version", 1)
            .put("artists", org.json.JSONArray().put(42))
        assertThrows(IllegalArgumentException::class.java) { RuaSettingsBackup.parse(nonString.toString()) }
    }

    @Test fun importsAllPortableSettings() {
        val result = RuaSettingsBackup.parse(backup(validSettings()))
        assertEquals("https://example.org", result.serverUrl)
        assertEquals(42.5f, result.radiusKm)
        assertTrue(result.categories.isEmpty())
        assertTrue(result.municipalities.isEmpty())
        assertEquals(setOf("rap_hiphop", "rock"), result.musicStyles)
        assertEquals(setOf("Hard GZ", "Los Niños del Caminito"), result.followedArtists)
        assertEquals("42.3358", result.anchorLat)
        assertTrue(result.notifications)
        assertTrue(result.onlyInterests)
    }

    @Test fun importsVersionOneBackupWithoutArtistList() {
        val oldSettings = JSONObject(validSettings().toString()).apply { remove("followed_artists") }
        val result = RuaSettingsBackup.parse(backup(oldSettings, version = 1))
        assertTrue(result.followedArtists.isEmpty())
        assertTrue(result.categories.isEmpty())
        assertTrue(result.musicStyles.isEmpty())
    }

    @Test fun rejectsTooManyOrBlankFollowedArtists() {
        assertThrows(IllegalArgumentException::class.java) {
            RuaSettingsBackup.parse(backup(validSettings().put("followed_artists", org.json.JSONArray(listOf(" ")))))
        }
    }

    @Test fun importsPreviousPrivateServerProfileArchive() {
        val root = JSONObject()
            .put("format", "es.rua.private-instance")
            .put("version", 1)
            .put("instance", JSONObject()
                .put("municipalities", org.json.JSONArray(listOf("Town One", "Town Two"))))
            .put("profile", JSONObject()
                .put("highlight", org.json.JSONArray(listOf("rap")))
                .put("notify", org.json.JSONArray(listOf("rap")))
                .put("show_others", false)
                .put("follow", org.json.JSONArray().put("Artist One")
                    .put(JSONObject().put("name", "Band Two").put("aliases", org.json.JSONArray(listOf("B2")))))
                .put("interests", JSONObject().put("rap", JSONObject()))
                .put("reach", JSONObject().put("anchors", org.json.JSONArray()
                    .put(JSONObject().put("place", "Town One").put("km", 25))
                    .put(JSONObject().put("place", "Town Two").put("km", 40)))))
        val result = RuaSettingsBackup.parse(root.toString())
        assertTrue(result.preserveServerUrl)
        assertFalse(result.includesNotifications)
        assertTrue(result.categories.isEmpty())
        assertEquals(setOf("rap_hiphop"), result.musicStyles)
        assertEquals(setOf("Artist One", "Band Two", "B2"), result.followedArtists)
        assertEquals("Town One", result.anchorCity)
        assertEquals(25f, result.radiusKm)
        assertTrue(result.onlyInterests)
        assertNotNull(result.migrationNotice)
    }

    @Test fun privateProfileImportPreservesExistingAgendaAndNotificationChoice() {
        val root = JSONObject()
            .put("format", "es.rua.private-instance").put("version", 1)
            .put("instance", JSONObject())
            .put("profile", JSONObject())
        val result = RuaSettingsBackup.parse(root.toString())
        assertTrue(result.preserveServerUrl)
        assertFalse(result.includesNotifications)
        assertTrue(result.followedArtists.isEmpty())
    }

    @Test fun rejectsUnknownFormatVersion() {
        val json = JSONObject(backup(validSettings())).put("version", 99).toString()
        assertThrows(IllegalArgumentException::class.java) { RuaSettingsBackup.parse(json) }
    }

    @Test fun rejectsInvalidRadiusAndCoordinates() {
        assertThrows(IllegalArgumentException::class.java) {
            RuaSettingsBackup.parse(backup(validSettings().put("radius_km", 999)))
        }
        assertThrows(IllegalArgumentException::class.java) {
            RuaSettingsBackup.parse(backup(validSettings().put("anchor_lat", "120")))
        }
    }

    @Test fun rejectsPartialCoordinatesAndNonHttpsUrl() {
        assertThrows(IllegalArgumentException::class.java) {
            RuaSettingsBackup.parse(backup(validSettings().put("anchor_lon", JSONObject.NULL)))
        }
        assertThrows(IllegalArgumentException::class.java) {
            RuaSettingsBackup.parse(backup(validSettings().put("server_url", "http://example.org")))
        }
    }

    @Test fun rejectsMalformedOrParameterizedBaseUrls() {
        listOf(
            "https://",
            "https://example.org?token=secret",
            "https://example.org#fragment",
            "https://example.org:99999",
            "https://user:pass@example.org"
        ).forEach { url ->
            assertThrows("URL should be rejected: $url", IllegalArgumentException::class.java) {
                RuaSettingsBackup.parse(backup(validSettings().put("server_url", url)))
            }
        }
    }

    @Test fun disablesOnlyInterestsWhenNoInterestIsSelected() {
        val result = RuaSettingsBackup.parse(backup(validSettings()
            .put("interest_categories", org.json.JSONArray())
            .put("interest_municipalities", org.json.JSONArray())
            .put("music_styles", org.json.JSONArray())
            .put("followed_artists", org.json.JSONArray())
            .put("only_interests", true)))
        assertFalse(result.onlyInterests)
    }
}
