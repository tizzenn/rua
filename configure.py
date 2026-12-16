#!/usr/bin/env python3
"""Configura Rúa para TU lugar y TU público sin tocar código.

  python configure.py --list                                   # perfiles disponibles
  python configure.py --name "Agenda de Lugo" --municipalities "Lugo,Ribadeo" --provinces "Lugo" --profile running
  python configure.py --everywhere --profile neutral           # sin límite geográfico, sin intereses fijos
  python configure.py --profile rap                            # vuelve al perfil de ejemplo
  python configure.py --anchors "Ciudad A:25,Ciudad B:25" --follow "Artista A,Artista B"   # alcance personal por distancia
  python configure.py --no-reach                               # vuelve a la lista de municipios

Escribe instance.json y profile.json (preferencias privadas) en RUA_CONFIG_DIR, fuera del árbol del código.
Las fuentes (sources.json) y los locales (venues.json) son de cada lugar: ver README, «Cambiar de lugar o de público»."""
import argparse, json, shutil
import core

PRESETS = core.ROOT / "presets"


def presets():
    return {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted(PRESETS.glob("*.json"))}


def parse_aliases(text):
    out = {}
    for part in filter(None, (x.strip() for x in (text or "").split(","))):
        if "=" not in part:
            raise SystemExit(f"Alias no válido «{part}»: usa Alias=Municipio (p. ej. Orense=Ourense).")
        k, v = (x.strip() for x in part.split("=", 1))
        if not k or not v:
            raise SystemExit(f"Alias no válido «{part}».")
        out[k] = v
    return out


def split(text):
    return [x.strip() for x in (text or "").split(",") if x.strip()]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--list", action="store_true", help="muestra los perfiles disponibles")
    ap.add_argument("--profile", help="perfil de intereses (ver --list)")
    ap.add_argument("--name", help="nombre de la agenda")
    ap.add_argument("--description", help="descripción corta")
    ap.add_argument("--municipalities", help="municipios de la agenda, separados por comas")
    ap.add_argument("--everywhere", action="store_true", help="sin límite geográfico (acepta cualquier municipio)")
    ap.add_argument("--provinces", help="provincias del entorno (no cuentan como municipio), separadas por comas")
    ap.add_argument("--aliases", help="alias de municipios: Orense=Ourense,Santiago=Santiago de Compostela")
    ap.add_argument("--anchors", help="alcance por distancia: Lugar:km,Lugar:km (p. ej. Ciudad A:25,Ciudad B:25). Activa geographic_mode=reach")
    ap.add_argument("--follow", help="artistas que sigues (se aceptan aunque estén lejos y se avisa), separados por comas")
    ap.add_argument("--no-reach", action="store_true", help="vuelve a la lista de municipios (quita el alcance por distancia)")
    ap.add_argument("--clear-sources", action="store_true", help="vacía sources.json (guarda copia .bak): úsalo al cambiar de lugar")
    ap.add_argument("--clear-venues", action="store_true", help="vacía venues.json (guarda copia .bak)")
    args = ap.parse_args(argv)
    available = presets()

    if args.list:
        for name, p in available.items():
            print(f"  {name:10} {p.get('description', '')}")
        return 0
    if args.no_reach and args.anchors:
        raise SystemExit("Usa --anchors o --no-reach, no los dos a la vez.")
    if args.everywhere and args.municipalities:
        raise SystemExit("Usa --municipalities o --everywhere, no las dos a la vez.")
    if args.profile and args.profile not in available:
        raise SystemExit(f"Perfil «{args.profile}» desconocido. Disponibles: {', '.join(available)}")

    inst_path = core.config_path("instance.json")
    inst = json.loads(inst_path.read_text(encoding="utf-8")) if inst_path.exists() else core.get_instance_config()
    if args.name is not None: inst["name"] = args.name
    if args.description is not None: inst["description"] = args.description
    if args.everywhere:
        inst["geographic_mode"] = "unrestricted"
    elif args.municipalities is not None:
        muni = split(args.municipalities)
        if not muni: raise SystemExit("--municipalities no puede estar vacío (usa --everywhere para no limitar).")
        inst["geographic_mode"], inst["municipalities"] = "local", muni
    if args.provinces is not None: inst["provinces"] = split(args.provinces)
    if args.aliases is not None: inst["municipality_aliases"] = parse_aliases(args.aliases)
    inst_path.write_text(json.dumps(inst, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    if args.anchors is not None:
        inst["geographic_mode"] = "reach"
    if args.no_reach and inst.get("geographic_mode") == "reach":
        inst["geographic_mode"] = "local"
    inst_path.write_text(json.dumps(inst, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    prof_path = core.config_path("profile.json")
    if args.anchors is not None or args.follow is not None or args.no_reach:
        base = json.loads(prof_path.read_text(encoding="utf-8")) if prof_path.exists() else \
            {k: v for k, v in available["neutral"].items() if k != "description"}
        if args.profile:
            base = {k: v for k, v in available[args.profile].items() if k != "description"}
        if args.anchors is not None:
            anchors = []
            for part in filter(None, (x.strip() for x in args.anchors.split(","))):
                place, _, km = part.rpartition(":")
                try: anchors.append({"place": place.strip(), "km": float(km)})
                except ValueError: raise SystemExit(f"Ancla no válida «{part}»: usa Lugar:km (p. ej. Ciudad A:25).")
                if not place.strip() or float(km) <= 0: raise SystemExit(f"Ancla no válida «{part}»: usa Lugar:km con km > 0.")
            if not anchors: raise SystemExit("--anchors no puede estar vacío.")
            old = base.get("reach") or {}
            base["reach"] = {**{k: v for k, v in old.items() if k != "anchors"}, "anchors": anchors}
        if args.no_reach:
            base["reach"] = None
        if args.follow is not None:
            base["follow"] = split(args.follow)
        prof_path.write_text(json.dumps(base, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        if args.anchors is not None:
            import geo
            unknown = [a["place"] for a in anchors if geo.find_place(a["place"]) is None]
            if unknown:
                print(f"AVISO: no encuentro estos lugares en places.csv: {', '.join(unknown)}. Revisa el nombre o añádelos a places_overrides.csv.")

    if args.profile and args.anchors is None and args.follow is None and not args.no_reach:
        profile = {k: v for k, v in available[args.profile].items() if k != "description"}
        valid = {c["id"] for c in json.loads((core.config_path("categories.json") if core.config_path("categories.json").exists()
                                              else core.ROOT / "categories.json").read_text(encoding="utf-8"))}
        used = set(profile.get("highlight", [])) | set(profile.get("notify", [])) | set(profile.get("interests", {})) | set(profile.get("category_rules", {}))
        unknown = sorted(used - valid)
        if unknown:
            raise SystemExit(f"El perfil usa categorías que no existen en categories.json: {', '.join(unknown)}")
        core.config_path("profile.json").write_text(json.dumps(profile, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    for flag, name in ((args.clear_sources, "sources.json"), (args.clear_venues, "venues.json")):
        if flag:
            path = core.config_path(name)
            if path.exists(): shutil.copyfile(path, path.with_suffix(".json.bak"))
            path.write_text("[]\n" if name == "sources.json" else '{"venues": []}\n', encoding="utf-8")

    cfg, prof = core.get_instance_config(), core.get_profile()   # valida lo escrito: si algo está mal, falla aquí
    where = "cualquier lugar" if cfg["geographic_mode"] == "unrestricted" else ", ".join(cfg["municipalities"])
    print(f"Agenda «{cfg['name']}» · lugares: {where}")
    print(f"Perfil: {prof['name'] or '(sin nombre)'} · destacar: {prof['highlight'] or 'nada'} · avisar: {prof['notify'] or 'nada'}"
          + (" · ES UN EJEMPLO" if prof["example"] else ""))
    if args.municipalities and not args.clear_sources:
        print("Recuerda: sources.json y venues.json siguen siendo los de antes. Para otro lugar, ajústalos (README) o usa --clear-sources.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
