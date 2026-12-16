package es.rua.app

/**
 * Intereses de cada persona. Vacío = sin filtro: la app no asume ningún lugar ni ningún tema.
 * Los temas son ids de categoría de la agenda; los lugares, nombres de municipio.
 */
data class Interests(val categories: Set<String> = emptySet(), val municipalities: Set<String> = emptySet()) {
    val isEmpty: Boolean get() = categories.isEmpty() && municipalities.isEmpty()

    fun matches(a: RuaActivity): Boolean =
        (categories.isEmpty() || a.categoryIds.any { it in categories }) &&
        (municipalities.isEmpty() || municipalities.any { it.equals(a.municipality, ignoreCase = true) })
}

object Activities {
    /**
     * Identidad de una actividad para saber si ya se avisó. Se basa en el CONTENIDO (título, municipio y día) y no en el id:
     * si el servidor reconstruye su base de datos los ids vuelven a empezar y una novedad real podría confundirse con una vista.
     */
    fun key(a: RuaActivity): String = listOf(
        a.title.trim().lowercase(),
        a.municipality.trim().lowercase(),
        a.venue.trim().lowercase(),
        a.startsAt.trim()
    ).joinToString("\u001f")

    /** Estado normalizado para detectar cambios sin avisar por cambios menores de descripción. */
    fun statusFingerprint(activity: RuaActivity): String =
        activity.status.trim().lowercase().let { status ->
            when (status) {
                "canceled" -> "cancelled"
                "" -> "unknown"
                else -> status
            }
        }

    data class Notice(val activity: RuaActivity, val statusChanged: Boolean)

    /**
     * Devuelve novedades y cambios de estado de actividades que encajan con los intereses.
     * Las cancelaciones también se notifican: son un cambio importante, no deben desaparecer en silencio.
     */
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

    /** Compatibilidad con la API anterior, usada por tests/consumidores que solo guardan claves. */
    fun notifiable(activities: List<RuaActivity>, known: Set<String>, interests: Interests): List<RuaActivity> =
        activities.filter { key(it) !in known && !it.status.equals("cancelled", ignoreCase = true) && interests.matches(it) }

    /** Municipios presentes en los datos (nunca una lista fija): la app sirve para cualquier lugar. */
    fun municipalities(activities: List<RuaActivity>): List<String> =
        activities.map { it.municipality.trim() }.filter { it.isNotEmpty() }.distinct().sortedBy { it.lowercase() }

    /** Primero lo que encaja con tus intereses; el resto conserva su orden. */
    fun ordered(activities: List<RuaActivity>, interests: Interests): List<RuaActivity> =
        if (interests.isEmpty) activities else activities.sortedByDescending { interests.matches(it) }

    /** Intereses iniciales: lo que la agenda propone avisar (o destacar), sin tocar los lugares. */
    fun defaultInterests(profile: RuaProfile): Interests =
        Interests(categories = (profile.notify.ifEmpty { profile.highlight }).toSet())

    /** Temas a ofrecer: solo los que existen en los datos (más los ya elegidos), con su nombre legible si se conoce. */
    fun categoryChoices(activities: List<RuaActivity>, names: Map<String, String>, selected: Set<String>): Map<String, String> {
        val present = activities.flatMap { it.categoryIds }.toSet() + selected
        return present.associateWith { names[it] ?: it }.toList().sortedBy { it.second.lowercase() }.toMap(LinkedHashMap())
    }
}
