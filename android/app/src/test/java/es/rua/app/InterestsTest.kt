package es.rua.app

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class InterestsTest {
    private fun act(
        id: String = "", title: String = "X", municipality: String = "Vigo", cats: List<String> = emptyList(),
        status: String = "scheduled", startsAt: String = "2026-12-01", entities: List<String> = emptyList()
    ) = RuaActivity(
        id = id, title = title, description = "", municipality = municipality, venue = "", address = "",
        startsAt = startsAt, endsAt = "", eventType = "", status = status, verification = "", sourceName = "",
        sourceUrl = "", ticketUrl = "", announcedAt = "", registrationOpensAt = "",
        categories = emptyList(), entities = entities, categoryIds = cats
    )

    @Test fun emptyInterestsMatchEverything() {
        assertTrue(Interests().isEmpty)
        assertTrue(Interests().matches(act(cats = listOf("lo-que-sea"), municipality = "Cualquier sitio")))
    }

    @Test fun categoriesMatchById() {
        val i = Interests(categories = setOf("rap"))
        assertTrue(i.matches(act(cats = listOf("musica", "rap"))))
        assertFalse(i.matches(act(cats = listOf("teatro"))))
        assertFalse(i.matches(act(cats = emptyList())))
    }

    @Test fun municipalitiesMatchIgnoringCaseAndCombineWithCategories() {
        val i = Interests(categories = setOf("rap"), municipalities = setOf("vigo"))
        assertTrue(i.matches(act(cats = listOf("rap"), municipality = "Vigo")))
        assertFalse(i.matches(act(cats = listOf("rap"), municipality = "Lugo")))
        assertFalse(i.matches(act(cats = listOf("teatro"), municipality = "Vigo")))
        assertTrue(Interests(municipalities = setOf("Lugo")).matches(act(municipality = "LUGO")))
    }

    @Test fun musicStyleTagsMatchPublishedActivityText() {
        val rap = Interests(musicStyles = setOf("rap_hiphop"))
        assertTrue(rap.matches(act(title = "Noche de Hip-Hop en Vigo")))
        assertTrue(rap.matches(act(title = "Batalla de freestyle")))
        assertFalse(rap.matches(act(title = "Festival de teatro")))
        val rock = Interests(musicStyles = setOf("rock"))
        assertTrue(rock.matches(act(title = "Rock en directo")))
        assertFalse(rock.matches(act(title = "Popular festa")))
    }

    @Test fun multipleMusicStylesAreCombinedAsAlternatives() {
        val interests = Interests(musicStyles = setOf("jazz", "flamenco_world"))
        assertTrue(interests.matches(act(title = "Noche de jazz")))
        assertTrue(interests.matches(act(title = "Festival flamenco")))
        assertFalse(interests.matches(act(title = "Concierto pop")))
    }

    @Test fun followedArtistsMatchEntityNamesWithoutRequiringMusicCategory() {
        val interests = Interests(followedArtists = setOf("Hard GZ", "Los Niños del Caminito"))
        assertTrue(interests.matches(act(title = "Concierto", cats = listOf("musica"), entities = listOf("Hard GZ"))))
        assertTrue(interests.matches(act(title = "Sesión", cats = emptyList(), entities = listOf("LOS NIÑOS DEL CAMINITO"))))
        assertFalse(interests.matches(act(title = "Otro artista", cats = listOf("musica"), entities = listOf("Otro"))))
        val placeBound = Interests(followedArtists = setOf("Hard GZ"), municipalities = setOf("Vigo"))
        assertFalse(placeBound.matches(act(title = "Hard GZ", entities = listOf("Hard GZ"), municipality = "Lugo")))
        assertTrue(placeBound.matches(act(entities = listOf("Hard GZ"), municipality = "Vigo")))
        assertFalse(interests.isEmpty)
    }

    @Test fun notifiableOnlyNewRelevantAndNotCancelled() {
        val seen = act(id = "1", title = "Vista", cats = listOf("rap"))
        val all = listOf(
            seen, act(id = "2", title = "Nueva rap", cats = listOf("rap")),
            act(id = "3", title = "Nueva teatro", cats = listOf("teatro")), act(id = "4", title = "Cancelada", cats = listOf("rap"), status = "cancelled")
        )
        val got = Activities.notifiable(all, known = setOf(Activities.key(seen)), interests = Interests(categories = setOf("rap")))
        assertEquals(listOf("2"), got.map { it.id })
        val everyone = Activities.notifiable(all, known = setOf(Activities.key(seen)), interests = Interests())
        assertEquals(listOf("2", "3"), everyone.map { it.id })
    }

    @Test fun noticesIncludeNewActivitiesAndStatusChangesIncludingCancellation() {
        val existing = act(id = "1", title = "Festival", status = "scheduled", cats = listOf("rap"))
        val changed = existing.copy(status = "cancelled")
        val fresh = act(id = "2", title = "Nuevo", status = "scheduled", cats = listOf("rap"))
        val ignored = act(id = "3", title = "Teatro", status = "postponed", cats = listOf("teatro"))
        val alreadyCancelled = act(id = "4", title = "Cancelada antes de conocerla", status = "cancelled", cats = listOf("rap"))
        val known = mapOf(Activities.key(existing) to "scheduled")
        val notices = Activities.notices(listOf(existing, changed, fresh, ignored, alreadyCancelled), known, Interests(categories = setOf("rap")))
        assertEquals(listOf("Festival", "Nuevo"), notices.map { it.activity.title })
        assertEquals(listOf(true, false), notices.map { it.statusChanged })
    }

    @Test fun followedArtistPreferencesAreUsedForNewActivityNotices() {
        val known = act(id = "1", title = "Ya vista", entities = listOf("Hard GZ"))
        val fresh = act(id = "2", title = "Hard GZ en directo", entities = listOf("Hard GZ"))
        val unrelated = act(id = "3", title = "Otro", entities = listOf("Otro artista"))
        val notices = Activities.notices(
            listOf(known, fresh, unrelated),
            mapOf(Activities.key(known) to Activities.statusFingerprint(known)),
            Interests(followedArtists = setOf("Hard GZ"))
        )
        assertEquals(listOf("Hard GZ en directo"), notices.map { it.activity.title })
    }

    @Test fun statusComparisonIgnoresWhitespaceAndCase() {
        val event = act(status = " Scheduled ")
        assertTrue(Activities.notices(listOf(event), mapOf(Activities.key(event) to "scheduled"), Interests()).isEmpty())
    }

    @Test fun keyIsContentBasedAndIgnoresTheServerId() {
        assertEquals("t|lugo|2026-12-01", Activities.key(act(title = " T ", municipality = "Lugo")))
        // mismo contenido con otro id (base de datos reconstruida): sigue siendo «ya visto»
        assertEquals(Activities.key(act(id = "1", title = "Reality", municipality = "Vigo", startsAt = "2026-12-04T22:00:00+01:00")),
                     Activities.key(act(id = "77", title = "Reality", municipality = "Vigo", startsAt = "2026-12-04T22:00:00+01:00")))
        // mismo id con otro contenido (ids reutilizados): es una novedad real
        val known = setOf(Activities.key(act(id = "5", title = "Vieja", startsAt = "2026-12-01")))
        val fresh = act(id = "5", title = "Nueva", startsAt = "2026-12-02", cats = listOf("rap"))
        assertEquals(listOf("5"), Activities.notifiable(listOf(fresh), known, Interests()).map { it.id })
    }

    @Test fun municipalitiesComeFromTheDataNotFromAFixedList() {
        val data = listOf(act(municipality = "Madrid"), act(municipality = "Alcalá"), act(municipality = "Madrid"), act(municipality = " "))
        assertEquals(listOf("Alcalá", "Madrid"), Activities.municipalities(data))
        assertEquals(emptyList<String>(), Activities.municipalities(emptyList()))
    }

    @Test fun orderedPutsInterestsFirstAndKeepsRelativeOrder() {
        val data = listOf(act(id = "a", cats = listOf("x")), act(id = "b", cats = listOf("rap")), act(id = "c", cats = listOf("y")), act(id = "d", cats = listOf("rap")))
        assertEquals(listOf("b", "d", "a", "c"), Activities.ordered(data, Interests(categories = setOf("rap"))).map { it.id })
        assertEquals(listOf("a", "b", "c", "d"), Activities.ordered(data, Interests()).map { it.id })
    }

    @Test fun categoryChoicesOnlyPresentOrSelectedWithReadableNames() {
        val data = listOf(act(cats = listOf("rap", "musica")), act(cats = listOf("musica")))
        val names = mapOf("rap" to "Rap y hip-hop", "musica" to "Música", "teatro" to "Teatro", "cine" to "Cine")
        val got = Activities.categoryChoices(data, names, selected = setOf("cine"))
        assertEquals(listOf("cine", "musica", "rap"), got.keys.toList())          // «teatro» no aparece: no hay datos
        assertEquals("Rap y hip-hop", got["rap"])
        assertEquals("desconocida", Activities.categoryChoices(listOf(act(cats = listOf("desconocida"))), emptyMap(), emptySet())["desconocida"])
    }
}
