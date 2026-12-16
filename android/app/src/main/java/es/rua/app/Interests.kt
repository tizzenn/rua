package es.rua.app

import java.text.Normalizer
import java.util.Locale

/** Estilos para etiquetar intereses musicales en el dispositivo, sin catálogo remoto obligatorio. */
object MusicStyles {
    data class Style(val id: String, val label: String, val terms: List<String>)

    val all = listOf(
        Style("rap_hiphop", "Rap / Hip-hop", listOf("rap", "hip hop", "hip-hop", "boom bap", "freestyle", "cypher")),
        Style("trap_drill", "Trap / Drill", listOf("trap", "drill", "rage rap")),
        Style("reggaeton_urbano", "Reggaetón / Urbano latino", listOf("reggaeton", "reguetón", "dembow", "urbano latino", "perreo")),
        Style("pop", "Pop", listOf("pop", "synth pop", "electropop", "dance pop")),
        Style("indie_alternative", "Indie / Alternativo", listOf("indie", "alternativo", "alternative", "shoegaze", "dream pop", "post-rock")),
        Style("rock", "Rock", listOf("rock", "hard rock", "classic rock", "garage rock")),
        Style("metal", "Metal", listOf("metal", "heavy metal", "death metal", "black metal", "metalcore", "doom")),
        Style("punk_hardcore", "Punk / Hardcore", listOf("punk", "hardcore", "post-punk", "oi!")),
        Style("electronic_techno", "Electrónica / Techno", listOf("electronica", "electronic", "techno", "trance", "idm")),
        Style("house", "House", listOf("house", "deep house", "tech house", "disco house")),
        Style("drum_bass_breakbeat", "Drum & Bass / Breakbeat", listOf("drum and bass", "drum & bass", "dnb", "jungle", "breakbeat", "uk garage")),
        Style("ambient_experimental", "Ambient / Experimental", listOf("ambient", "experimental", "drone", "noise", "contemporanea experimental")),
        Style("jazz", "Jazz", listOf("jazz", "bebop", "swing", "big band")),
        Style("blues_soul", "Blues / Soul", listOf("blues", "soul", "gospel")),
        Style("funk_disco", "Funk / Disco", listOf("funk", "disco", "boogie")),
        Style("rnb_neosoul", "R&B / Neo-soul", listOf("r&b", "rnb", "rhythm and blues", "neo soul", "neosoul")),
        Style("folk_trad", "Folk / Tradicional", listOf("folk", "tradicional", "folk galego", "musica tradicional", "world music")),
        Style("cantautor", "Cantautor / Canción de autor", listOf("cantautor", "cancion de autor", "singer-songwriter")),
        Style("clasica_opera", "Clásica / Ópera", listOf("clasica", "musica clasica", "opera", "lirica", "orquesta sinfonica")),
        Style("flamenco_world", "Flamenco / Fusión", listOf("flamenco", "rumba", "latin jazz", "mestizaje", "fusion"))
    )

    fun normalize(value: String): String = Normalizer.normalize(value.lowercase(Locale.ROOT), Normalizer.Form.NFD)
        .replace(Regex("\\p{Mn}+"), "")
        .replace(Regex("[^a-z0-9&+]+"), " ")
        .trim()

    fun matches(activity: RuaActivity, selected: Set<String>): Boolean {
        if (selected.isEmpty()) return false
        val haystack = normalize(listOf(activity.title, activity.description)
            .plus(activity.categories).plus(activity.categoryIds).joinToString(" "))
        return all.filter { it.id in selected }.any { style ->
            style.terms.any { term ->
                val needle = normalize(term)
                Regex("(^| )" + Regex.escape(needle).replace(" ", " +") + "($| )").containsMatchIn(haystack)
            }
        }
    }
}

/**
 * Preferencias personales locales. Vacío = sin filtro.
 * Las categorías y municipios se conservan solo para leer preferencias antiguas;
 * la interfaz actual utiliza estilos musicales y artistas.
 */
data class Interests(
    val categories: Set<String> = emptySet(),
    val municipalities: Set<String> = emptySet(),
    val followedArtists: Set<String> = emptySet(),
    val musicStyles: Set<String> = emptySet()
) {
    val isEmpty: Boolean get() = categories.isEmpty() && municipalities.isEmpty() &&
        followedArtists.isEmpty() && musicStyles.isEmpty()

    fun matches(a: RuaActivity): Boolean {
        val hasTopicPreference = categories.isNotEmpty() || followedArtists.isNotEmpty() || musicStyles.isNotEmpty()
        val topicMatch = !hasTopicPreference ||
            a.categoryIds.any { it in categories } ||
            a.entities.any { entity -> followedArtists.any { it.equals(entity, ignoreCase = true) } } ||
            MusicStyles.matches(a, musicStyles)
        val placeMatch = municipalities.isEmpty() ||
            municipalities.any { it.equals(a.municipality, ignoreCase = true) }
        return topicMatch && placeMatch
    }
}

object Activities {
    fun key(a: RuaActivity): String =
        "${a.title.trim().lowercase()}|${a.municipality.trim().lowercase()}|${a.startsAt.take(10)}"

    fun statusFingerprint(activity: RuaActivity): String = activity.status.trim().lowercase().ifBlank { "unknown" }

    data class Notice(val activity: RuaActivity, val statusChanged: Boolean)

    fun notices(activities: List<RuaActivity>, knownStates: Map<String, String>, interests: Interests): List<Notice> =
        activities.mapNotNull { activity ->
            if (!interests.matches(activity)) return@mapNotNull null
            val previous = knownStates[key(activity)]
            val current = statusFingerprint(activity)
            when {
                previous == null && current !in setOf("cancelled", "canceled") -> Notice(activity, statusChanged = false)
                previous == null -> null
                previous != current -> Notice(activity, statusChanged = true)
                else -> null
            }
        }

    fun notifiable(activities: List<RuaActivity>, known: Set<String>, interests: Interests): List<RuaActivity> =
        activities.filter { key(it) !in known && !it.status.equals("cancelled", ignoreCase = true) && interests.matches(it) }

    fun municipalities(activities: List<RuaActivity>): List<String> =
        activities.map { it.municipality.trim() }.filter { it.isNotEmpty() }.distinct().sortedBy { it.lowercase() }

    fun ordered(activities: List<RuaActivity>, interests: Interests): List<RuaActivity> =
        if (interests.isEmpty) activities else activities.sortedByDescending { interests.matches(it) }

    fun categoryChoices(activities: List<RuaActivity>, names: Map<String, String>, selected: Set<String>): Map<String, String> {
        val present = activities.flatMap { it.categoryIds }.toSet() + selected
        return present.associateWith { names[it] ?: it }.toList().sortedBy { it.second.lowercase() }.toMap(LinkedHashMap())
    }
}
