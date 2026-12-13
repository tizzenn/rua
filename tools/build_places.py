#!/usr/bin/env python3
"""Genera places.csv (municipio -> lat/lon) para las provincias que elijas. Solo hace falta ejecutarlo al cambiar de región.

  python tools/build_places.py --provinces 15,27,32,36 --out places.csv        # Galicia (códigos INE de provincia)

Fuentes (GitHub, sin claves):
  · INE por municipio (codeforspain/ds-organizacion-administrativa)  -> nombres y códigos oficiales
  · GeoNames (lutangar/cities.json)                                  -> coordenadas del NÚCLEO urbano (precisión ~1-3 km)
  · Códigos postales GeoNames (zauberware/postal-codes-json-xml-csv) -> SOLO como último recurso: son aproximadas (hasta ~10 km)
Además se aplica places_overrides.csv (ine,nombre,lat,lon,nota) con correcciones manuales: gana siempre.
Fuera de España: escribe tu propio places.csv (columnas: ine,nombre,provincia,lat,lon,fuente,precision_km)."""
import argparse, csv, io, json, re, statistics, sys, unicodedata, urllib.request, zipfile
from pathlib import Path

RAW = "https://raw.githubusercontent.com"
URL_INE = RAW + "/codeforspain/ds-organizacion-administrativa/master/data/municipios.csv"
URL_GEONAMES = RAW + "/lutangar/cities.json/master/cities.json"
URL_POSTAL = RAW + "/zauberware/postal-codes-json-xml-csv/master/data/ES.zip"
PROVINCES = {"15": "A Coruña", "27": "Lugo", "32": "Ourense", "36": "Pontevedra"}
GN_ADMIN2 = {"C": "15", "LU": "27", "OR": "32", "PO": "36"}          # provincia GeoNames -> INE (solo Galicia)
ARTICLES = ("a ", "o ", "as ", "os ")


def norm(s):
    s = "".join(c for c in unicodedata.normalize("NFKD", s.lower()) if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", s.replace("-", " ")).strip()


def fix_ine_name(n):
    """Estilo INE «Coruña, A» -> «A Coruña»."""
    m = re.match(r"^(.*), (A|O|As|Os)$", n.strip())
    return f"{m.group(2)} {m.group(1)}" if m else n.strip()


def strip_article(n):
    n = norm(n)
    for a in ARTICLES:
        if n.startswith(a): return n[len(a):]
    return n


def fetch(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "rua-build-places"}), timeout=180) as r:
        return r.read()


def build(provinces, overrides_path):
    ine = {r["municipio_id"]: fix_ine_name(r["nombre"]) for r in csv.DictReader(io.StringIO(fetch(URL_INE).decode("utf-8")))
           if r["municipio_id"][:2] in provinces}
    geonames = [c for c in json.loads(fetch(URL_GEONAMES)) if c["country"] == "ES" and GN_ADMIN2.get(c["admin2"]) in provinces]
    with zipfile.ZipFile(io.BytesIO(fetch(URL_POSTAL))) as z:
        postal = json.loads(z.read("zipcodes.es.json"))
    pts = {}
    for p in postal:
        if p["community_code"][:2] in provinces:
            pts.setdefault(p["community_code"], []).append((float(p["latitude"]), float(p["longitude"])))
    overrides = {}
    if overrides_path and Path(overrides_path).exists():
        with open(overrides_path, encoding="utf-8", newline="") as fh:
            for r in csv.DictReader(fh):
                if r["ine"] and r.get("lat"): overrides[r["ine"]] = r
    rows, stats = [], {"manual": 0, "geonames": 0, "postal": 0, "sin datos": 0}
    for code, name in sorted(ine.items()):
        prov, key = PROVINCES.get(code[:2], code[:2]), strip_article(name)
        if code in overrides:
            o = overrides[code]; rows.append((code, name, prov, float(o["lat"]), float(o["lon"]), "manual", 2)); stats["manual"] += 1; continue
        cands = [g for g in geonames if GN_ADMIN2[g["admin2"]] == code[:2]
                 and (strip_article(g["name"]) == key or strip_article(g["name"]).startswith(key + " do ") or strip_article(g["name"]).startswith(key + " de "))]
        exact = [g for g in cands if strip_article(g["name"]) == key]
        pick = (exact or cands or [None])[0]
        if pick:
            rows.append((code, name, prov, round(float(pick["lat"]), 4), round(float(pick["lng"]), 4), "geonames", 3)); stats["geonames"] += 1
        elif pts.get(code):
            p = pts[code]
            rows.append((code, name, prov, round(statistics.median(x[0] for x in p), 4), round(statistics.median(x[1] for x in p), 4), "postal", 10)); stats["postal"] += 1
        else:
            stats["sin datos"] += 1; print(f"  sin coordenadas: {code} {name}", file=sys.stderr)
    return rows, stats


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--provinces", default="15,27,32,36", help="códigos INE de provincia, separados por comas")
    ap.add_argument("--out", default="places.csv"); ap.add_argument("--overrides", default="places_overrides.csv")
    a = ap.parse_args(argv)
    rows, stats = build({p.strip() for p in a.provinces.split(",")}, a.overrides)
    with open(a.out, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f); w.writerow(["ine", "nombre", "provincia", "lat", "lon", "fuente", "precision_km"]); w.writerows(rows)
    print(f"{len(rows)} municipios escritos en {a.out} · por fuente: {stats}")


if __name__ == "__main__":
    main()
