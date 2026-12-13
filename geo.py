"""Geografía de Rúa: municipio -> coordenadas, distancias y alcance personal («hasta dónde voy»).

El alcance no es un filtro de municipios: cada ancla (tu ciudad, otra a la que vas a veces) tiene un radio en km;
lo que cuenta como «cerca» depende del interés (a un artista que sigues vas más lejos), de la época del año
(en invierno menos) y del modo (p. ej. «escapada» amplía el radio y activa otras anclas)."""
import csv, math, re, unicodedata
from dataclasses import dataclass
from datetime import date
import core

ARTICLES = ("a ", "o ", "as ", "os ")
BUILTIN_ALIASES = {"orense": "Ourense", "santiago": "Santiago de Compostela", "compostela": "Santiago de Compostela",
                   "la coruna": "A Coruña", "coruna": "A Coruña", "porrino": "O Porriño", "cangas do morrazo": "Cangas"}


def norm_place(text):
    t = re.sub(r"\(.*?\)", " ", text or "")
    t = "".join(c for c in unicodedata.normalize("NFKD", t.lower()) if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", t.replace("-", " ").replace("/", " ")).strip()


def strip_article(key):
    for a in ARTICLES:
        if key.startswith(a): return key[len(a):]
    return key


@dataclass(frozen=True)
class Place:
    name: str
    lat: float
    lon: float
    province: str = ""
    source: str = ""
    precision_km: float = 0.0


_CACHE = {}


def load_places():
    """Devuelve (por_clave, regex_de_búsqueda). places.csv se genera con tools/build_places.py."""
    path = core.config_path("places.csv")
    if not path.exists(): path = core.ROOT / "places.csv"
    stamp = (str(path), path.stat().st_mtime_ns if path.exists() else 0)
    if _CACHE.get("stamp") == stamp: return _CACHE["value"]
    by_key, dup = {}, set()
    if path.exists():
        with open(path, encoding="utf-8", newline="") as fh:
            for r in csv.DictReader(fh):
                try:
                    p = Place(r["nombre"], float(r["lat"]), float(r["lon"]), r.get("provincia", ""), r.get("fuente", ""), float(r.get("precision_km") or 0))
                except (KeyError, ValueError):
                    continue
                for k in {norm_place(p.name), strip_article(norm_place(p.name))}:
                    if k in by_key and by_key[k].name != p.name: dup.add(k)
                    by_key.setdefault(k, p)
    for k in dup: by_key.pop(k, None)            # nombre repetido en varias provincias: ambiguo, mejor no adivinar
    keys = sorted((k for k in by_key if len(k) >= 3), key=len, reverse=True)
    rx = re.compile(r"(?<![\w])(" + "|".join(re.escape(k) for k in keys) + r")(?![\w])") if keys else None
    _CACHE.update(stamp=stamp, value=(by_key, rx))
    return _CACHE["value"]


def find_place(text):
    """Lugar conocido para un nombre de municipio (con alias del proyecto y del instance.json) o None."""
    by_key, _ = load_places()
    k = norm_place(text)
    if not k: return None
    aliases = {norm_place(a): v for a, v in core.get_instance_config().get("municipality_aliases", {}).items()}
    k = norm_place(aliases.get(k) or BUILTIN_ALIASES.get(k) or text)
    return by_key.get(k) or by_key.get(strip_article(k))


def scan_text(text):
    """Lugares distintos mencionados en un texto libre (el más largo primero: «Santiago de Compostela» antes que «Santiago»)."""
    by_key, rx = load_places()
    if not rx: return []
    found, seen = [], set()
    for m in rx.finditer(norm_place(text)):
        p = by_key.get(m.group(1))
        if p and p.name not in seen: seen.add(p.name); found.append(p)
    return found


def haversine_km(lat1, lon1, lat2, lon2):
    p1, p2 = math.radians(lat1), math.radians(lat2)
    h = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2
    return 2 * 6371.0088 * math.asin(math.sqrt(h))


class Reach:
    """Alcance configurado en profile.json › reach (ya validado por core.get_profile)."""

    def __init__(self, cfg, today=None, mode=None):
        self.cfg, self.today = cfg, today or date.today()
        self.mode = mode if mode in cfg["modes"] else cfg["mode"]
        self.season_factor = next((s["factor"] for s in cfg["seasons"] if self.today.month in s["months"]), 1.0)
        self.mode_factor = cfg["modes"][self.mode]
        self.factor = self.season_factor * self.mode_factor
        self.anchors = []
        for a in cfg["anchors"]:
            p = find_place(a["place"])
            if p: self.anchors.append({"name": a["place"], "lat": p.lat, "lon": p.lon, "km": a["km"], "modes": a.get("modes", [])})

    @classmethod
    def from_profile(cls, profile, today=None, mode=None):
        return cls(profile["reach"], today, mode) if profile.get("reach") else None

    def active(self):
        return [a for a in self.anchors if not a["modes"] or self.mode in a["modes"]]

    def distances(self, lat, lon):
        """Km a cada ancla (todas, estén activas o no): el cliente puede cambiar de modo sin volver a pedir datos."""
        return {a["name"]: round(haversine_km(lat, lon, a["lat"], a["lon"]), 1) for a in self.anchors}

    def ingest_ok(self, lat, lon):
        return any(haversine_km(lat, lon, a["lat"], a["lon"]) <= self.cfg["ingest_km"] for a in self.anchors)

    def assess(self, lat, lon, tier):
        """Cuánto dista, cuánto se permite para este interés y si entra en el alcance actual (mejor ancla activa)."""
        tiers, best = self.cfg["tiers"], None
        for a in self.active():
            d = haversine_km(lat, lon, a["lat"], a["lon"])
            allowed = tiers["followed"] if tier == "followed" else a["km"] * tiers.get(tier or "affine", 1.0) * self.factor
            slack = allowed - d
            if best is None or slack > best[0]:
                best = (slack, a["name"], d, allowed)
        if best is None: return {"distance_km": None, "allowed_km": None, "anchor": None, "in_reach": None}
        return {"distance_km": round(best[2], 1), "allowed_km": round(best[3], 1), "anchor": best[1], "in_reach": best[0] >= 0}
