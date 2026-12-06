"""Relevancia personal: ¿me interesa (artistas seguidos, afines, por descubrir) y entra en mi alcance?

Tres niveles de interés, de más a menos:
  followed  un artista que sigues (profile.follow): se acepta aunque esté lejos (reach.tiers.followed km)
  affine    encaja con tus temas (profile.highlight/notify, p. ej. «rap»): radio normal de cada ancla
  discover  música sin etiqueta de tu género, pero en una sala donde suele haber lo que te gusta:
            sirve para encontrar grupos emergentes que no conoces; radio reducido
Cada resultado explica por qué aparece («why») para poder ajustar el perfil con criterio."""
import re
import core, geo


def _pattern(name):
    return re.compile(r"(?<![\w])" + re.escape(core.norm(name)).replace(r"\ ", r"[\s-]?") + r"(?![\w])")


def _entity_names(activity):
    return [e.get("name", "") if isinstance(e, dict) else str(e) for e in activity.get("entities") or []]


def followed_in(activity, follow):
    """Artistas seguidos que aparecen en el título o en los intérpretes (no en la descripción: ahí hay demasiado ruido)."""
    text = core.norm(" ".join([activity.get("title") or "", *_entity_names(activity)]))
    return [f["name"] for f in follow if any(_pattern(n).search(text) for n in [f["name"], *f["aliases"]])]


def affine_categories(profile):
    return set(profile["highlight"]) | set(profile["notify"])


def venue_key(venue):
    return core.norm((venue or "").split(",")[0])


def venue_history(profile):
    """{sala: (actos, actos_de_tu_interés)} sobre TODO lo guardado (también lo pasado): la afinidad de una sala se aprende sola."""
    affine, follow = affine_categories(profile), profile["follow"]
    stats = {}
    with core.connect() as db:
        rows = db.execute("""SELECT a.title, v.name AS venue, GROUP_CONCAT(DISTINCT ac.category_id) AS cats
                             FROM activities a JOIN venues v ON v.id=a.venue_id
                             LEFT JOIN activity_categories ac ON ac.activity_id=a.id
                             WHERE v.name!='' AND a.review!='rejected' GROUP BY a.id""").fetchall()
    for r in rows:
        key = venue_key(r["venue"])
        if not key: continue
        total, mine = stats.get(key, (0, 0))
        hit = bool(set((r["cats"] or "").split(",")) & affine) or bool(followed_in({"title": r["title"]}, follow))
        stats[key] = (total + 1, mine + int(hit))
    return stats


def tier_for(activity, profile, stats, names):
    hits = followed_in(activity, profile["follow"])
    if hits:
        return "followed", [f"Sigues a {', '.join(hits)}"]
    shared = [c for c in activity.get("category_ids") or [] if c in affine_categories(profile)]
    if shared:
        return "affine", [f"Te interesa: {names.get(c, c)}" for c in shared]
    d = profile["discover"]
    if d.get("category") in (activity.get("category_ids") or []):
        total, mine = stats.get(venue_key(activity.get("venue")), (0, 0))
        if total >= d["min_events"] and mine / total >= d["min_share"]:
            return "discover", [f"Sala con {mine} de {total} actos de tu interés"]
    return None, []


def enrich(activities, profile, mode=None, today=None):
    """Añade a cada actividad: tier, why, lat/lon, dist (km a cada ancla), distance_km, allowed_km, anchor, in_reach."""
    reach = geo.Reach.from_profile(profile, today, mode)
    stats = venue_history(profile) if profile["discover"] else {}
    names = {c["id"]: c["name"] for c in core.get_categories()}
    out = []
    for a in activities:
        tier, why = tier_for(a, profile, stats, names)
        place = geo.find_place(a.get("municipality") or "")
        item = {**a, "tier": tier, "why": why, "lat": place.lat if place else None, "lon": place.lon if place else None,
                "dist": None, "distance_km": None, "allowed_km": None, "anchor": None, "in_reach": True}
        if reach:
            if place:
                item.update(reach.assess(place.lat, place.lon, tier)); item["dist"] = reach.distances(place.lat, place.lon)
                if item["in_reach"] is None: item["in_reach"] = False
            else:
                item["in_reach"] = tier == "followed"      # sin coordenadas solo se acepta lo que sigues
        out.append(item)
    return out


def notifiable_tiers(profile):
    return set(profile["notify_tiers"])
