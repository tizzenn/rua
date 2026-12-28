package es.rua.app

import org.json.JSONArray
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL
import java.net.URI
import java.io.ByteArrayOutputStream
import java.io.InputStream
import java.io.IOException

/** Cliente HTTP pequeño: sin SDKs propietarios ni dependencias de terceros. */
object RuaApi {
    private const val MAX_API_RESPONSE_BYTES = 8 * 1024 * 1024
    fun activities(baseUrl: String): List<RuaActivity> = parseActivities(get(baseUrl, "/api/activities"))

    /** Nombres legibles de las categorías (id -> nombre). Vacío si el servidor no lo ofrece. */
    fun categoryNames(baseUrl: String): Map<String, String> =
        try { parseCategories(get(baseUrl, "/api/categories")) } catch (_: Exception) { emptyMap() }

    private fun get(baseUrl: String, path: String): String {
        val base = normalizeBaseUrl(baseUrl)
        val connection = (URL("$base$path").openConnection() as HttpURLConnection).apply {
            requestMethod = "GET"
            connectTimeout = 10_000
            readTimeout = 15_000
            instanceFollowRedirects = false
            setRequestProperty("Accept", "application/json")
            setRequestProperty("Cache-Control", "no-cache")
        }
        try {
            val code = connection.responseCode
            val stream = if (code in 200..299) connection.inputStream else connection.errorStream
            val body = stream?.use { readUtf8Limited(it, MAX_API_RESPONSE_BYTES) }.orEmpty()
            if (code !in 200..299) throw IllegalStateException("El servidor respondió HTTP $code")
            return body
        } finally { connection.disconnect() }
    }

    fun parseActivities(body: String): List<RuaActivity> {
        val array = JSONObject(body).optJSONArray("activities") ?: return emptyList()
        return buildList {
            for (i in 0 until array.length()) {
                val item = array.optJSONObject(i) ?: continue
                val firstSource = item.optJSONArray("sources")?.optJSONObject(0)
                add(RuaActivity(
                    id = item.text("id"), title = item.text("title").ifBlank { "Actividad" },
                    description = item.text("description"), municipality = item.text("municipality"),
                    venue = item.text("venue"), address = item.text("address"),
                    startsAt = item.text("starts_at"), endsAt = item.text("ends_at"),
                    eventType = item.text("event_type"), status = item.text("status"),
                    verification = item.text("verification"),
                    sourceName = item.text("source_name").ifBlank { firstSource?.text("source_name").orEmpty() },
                    sourceUrl = item.text("source_url"), ticketUrl = item.text("ticket_url"),
                    announcedAt = item.text("announced_at"), registrationOpensAt = item.text("registration_opens_at"),
                    categories = item.strings("categories"),
                    entities = item.optJSONArray("entities")?.let { a ->
                        (0 until a.length()).mapNotNull { a.optJSONObject(it)?.text("name")?.takeIf { n -> n.isNotBlank() } }
                    }.orEmpty(),
                    categoryIds = item.strings("category_ids"),
                    highlight = item.optBoolean("highlight", false),
                    latitude = item.optionalDouble("latitude"), longitude = item.optionalDouble("longitude")
                ))
            }
        }
    }

    /** Serializa fichas para conservar una copia local aunque desaparezcan de la agenda remota. */
    fun encodeActivities(activities: List<RuaActivity>): String {
        val array = JSONArray()
        activities.forEach { activity ->
            array.put(JSONObject().apply {
                put("id", activity.id)
                put("title", activity.title)
                put("description", activity.description)
                put("municipality", activity.municipality)
                put("venue", activity.venue)
                put("address", activity.address)
                put("starts_at", activity.startsAt)
                put("ends_at", activity.endsAt)
                put("event_type", activity.eventType)
                put("status", activity.status)
                put("verification", activity.verification)
                put("source_name", activity.sourceName)
                put("source_url", activity.sourceUrl)
                put("ticket_url", activity.ticketUrl)
                put("announced_at", activity.announcedAt)
                put("registration_opens_at", activity.registrationOpensAt)
                put("categories", JSONArray(activity.categories))
                put("entities", JSONArray().apply { activity.entities.forEach { name -> put(JSONObject().put("name", name)) } })
                put("category_ids", JSONArray(activity.categoryIds))
                put("highlight", activity.highlight)
                put("latitude", activity.latitude ?: JSONObject.NULL)
                put("longitude", activity.longitude ?: JSONObject.NULL)
            })
        }
        return JSONObject().put("activities", array).toString()
    }

    fun parseCategories(body: String): Map<String, String> {
        val array = if (body.trimStart().startsWith("[")) JSONArray(body) else JSONObject(body).optJSONArray("categories") ?: JSONArray()
        val out = LinkedHashMap<String, String>()
        for (i in 0 until array.length()) {
            val c = array.optJSONObject(i) ?: continue
            val id = c.text("id")
            if (id.isNotBlank()) out[id] = c.text("name").ifBlank { id }
        }
        return out
    }

    fun normalizeBaseUrl(value: String): String {
        val clean = value.trim().trimEnd('/')
        val uri = runCatching { URI(clean) }.getOrNull()
        require(uri != null && uri.scheme.equals("https", ignoreCase = true) && !uri.host.isNullOrBlank()) {
            "Introduce una dirección HTTPS válida, incluido el nombre del servidor."
        }
        require(uri.userInfo == null) { "La dirección no puede incluir credenciales." }
        require(uri.rawQuery == null && uri.rawFragment == null) {
            "La dirección base no puede incluir parámetros ni fragmentos."
        }
        require(uri.port == -1 || uri.port in 1..65535) { "El puerto de la dirección no es válido." }
        return clean
    }
}

// En Android, optString() devuelve la palabra "null" cuando el JSON trae null (p. ej. venue): se evita aquí.
private fun JSONObject.text(key: String): String = if (isNull(key)) "" else optString(key)
private fun JSONObject.optionalDouble(key: String): Double? = if (isNull(key) || !has(key)) null else optDouble(key).takeIf { it.isFinite() }

private fun JSONObject.strings(key: String): List<String> {
    val a = optJSONArray(key) ?: return emptyList()
    return (0 until a.length()).mapNotNull { if (a.isNull(it)) null else a.optString(it) }
}

data class RuaActivity(
    val id: String, val title: String, val description: String, val municipality: String,
    val venue: String, val address: String, val startsAt: String, val endsAt: String,
    val eventType: String, val status: String, val verification: String,
    val sourceName: String, val sourceUrl: String, val ticketUrl: String,
    val announcedAt: String, val registrationOpensAt: String,
    val categories: List<String>, val entities: List<String>,
    val categoryIds: List<String> = emptyList(), val highlight: Boolean = false,
    val latitude: Double? = null, val longitude: Double? = null
)


/** Evita que una agenda remota/configurada provoque una reserva de memoria ilimitada. */
internal fun readUtf8Limited(input: InputStream, maxBytes: Int): String {
    require(maxBytes >= 0) { "El límite de lectura no puede ser negativo." }
    val output = ByteArrayOutputStream(minOf(maxBytes, 8192))
    val buffer = ByteArray(8192)
    var total = 0
    while (true) {
        val count = input.read(buffer)
        if (count < 0) break
        if (total + count > maxBytes) throw IOException("La respuesta de la agenda supera el límite configurado.")
        output.write(buffer, 0, count)
        total += count
    }
    return output.toString(Charsets.UTF_8.name())
}
