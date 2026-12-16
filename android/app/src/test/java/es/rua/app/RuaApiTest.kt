package es.rua.app

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.ByteArrayInputStream
import java.io.IOException

class RuaApiTest {
    @Test fun trimsTrailingSlash() {
        assertEquals("https://agenda.example", RuaApi.normalizeBaseUrl(" https://agenda.example/// "))
    }

    @Test fun keepsPathOfProjectSites() {
        assertEquals("https://usuario.github.io/rua", RuaApi.normalizeBaseUrl("https://usuario.github.io/rua/"))
    }

    @Test fun rejectsHttp() {
        assertThrows(IllegalArgumentException::class.java) { RuaApi.normalizeBaseUrl("http://agenda.example") }
    }

    @Test fun rejectsEmbeddedCredentials() {
        assertThrows(IllegalArgumentException::class.java) { RuaApi.normalizeBaseUrl("https://user:pass@agenda.example") }
    }

    @Test fun rejectsMalformedOrParameterizedBaseUrls() {
        assertThrows(IllegalArgumentException::class.java) { RuaApi.normalizeBaseUrl("https://") }
        assertThrows(IllegalArgumentException::class.java) { RuaApi.normalizeBaseUrl("https://agenda.example?token=secret") }
        assertThrows(IllegalArgumentException::class.java) { RuaApi.normalizeBaseUrl("https://agenda.example/#fragment") }
        assertThrows(IllegalArgumentException::class.java) { RuaApi.normalizeBaseUrl("https://agenda.example:70000") }
    }


    @Test fun responseReaderEnforcesByteLimitAndPreservesUtf8() {
        val content = "Rúa · Ourense"
        assertEquals(content, readUtf8Limited(ByteArrayInputStream(content.toByteArray(Charsets.UTF_8)), 100))
        assertThrows(IOException::class.java) {
            readUtf8Limited(ByteArrayInputStream(content.toByteArray(Charsets.UTF_8)), 4)
        }
    }

    private val sample = """
        {"activities":[
          {"id":7,"title":"Reality","description":"Concierto","municipality":"Vigo","venue":null,"address":null,"latitude":42.24,"longitude":-8.72,
           "starts_at":"2026-12-04T22:00:00+01:00","status":"scheduled","verification":"unverified",
           "source_url":"https://x.example/e","ticket_url":"","category_ids":["musica","rap"],
           "categories":["Música","Rap y hip-hop"],"highlight":true,
           "entities":[{"name":"Reality","entity_type":"artist"},{"name":null}],
           "sources":[{"source_name":"La Ganzúa","source_url":"https://x.example/e"}]},
          {"title":"","municipality":"Lugo"}
        ]}
    """.trimIndent()

    @Test fun jsonNullBecomesEmptyNotTheWordNull() {
        val a = RuaApi.parseActivities(sample)[0]
        assertEquals("", a.venue)
        assertEquals("", a.address)
        assertEquals("Vigo", a.municipality)
        assertEquals(42.24, a.latitude!!, 0.0001)
        assertEquals(-8.72, a.longitude!!, 0.0001)
    }

    @Test fun parsesIdsCategoriesHighlightEntitiesAndSource() {
        val a = RuaApi.parseActivities(sample)[0]
        assertEquals("7", a.id)
        assertEquals(listOf("musica", "rap"), a.categoryIds)
        assertEquals(listOf("Música", "Rap y hip-hop"), a.categories)
        assertTrue(a.highlight)
        assertEquals(listOf("Reality"), a.entities)
        assertEquals("La Ganzúa", a.sourceName)
    }

    @Test fun missingFieldsGetSafeDefaults() {
        val b = RuaApi.parseActivities(sample)[1]
        assertEquals("Actividad", b.title)
        assertEquals("", b.id)
        assertFalse(b.highlight)
        assertEquals(emptyList<String>(), b.categoryIds)
        assertEquals(null, b.latitude)
        assertEquals(null, b.longitude)
        assertEquals(emptyList<RuaActivity>(), RuaApi.parseActivities("""{"otra":1}"""))
    }

    @Test fun parsesProfileWithExampleFlag() {
        val p = RuaApi.parseProfile("""{"name":"Ejemplo","highlight":["rap"],"notify":["rap","teatro"],"show_others":false,"example":true}""")
        assertEquals("Ejemplo", p.name)
        assertEquals(listOf("rap"), p.highlight)
        assertEquals(listOf("rap", "teatro"), p.notify)
        assertFalse(p.showOthers)
        assertTrue(p.example)
        val neutral = RuaApi.parseProfile("""{}""")
        assertTrue(neutral.showOthers)
        assertFalse(neutral.example)
        assertEquals(emptyList<String>(), neutral.notify)
    }

    @Test fun parsesCategoriesObjectAndArrayForms() {
        val expected = mapOf("musica" to "Música", "rap" to "Rap y hip-hop")
        val obj = """{"categories":[{"id":"musica","name":"Música"},{"id":"rap","name":"Rap y hip-hop"},{"name":"sin id"}]}"""
        assertEquals(expected, RuaApi.parseCategories(obj))
        assertEquals(expected, RuaApi.parseCategories("""[{"id":"musica","name":"Música"},{"id":"rap","name":"Rap y hip-hop"}]"""))
        assertEquals("solo-id", RuaApi.parseCategories("""[{"id":"solo-id"}]""").getValue("solo-id"))
    }
}
