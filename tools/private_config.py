#!/usr/bin/env python3
"""Importa/exporta el perfil privado de una instancia Rúa, fuera del repositorio."""

import argparse
import json
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import core  # noqa: E402

FORMAT = "es.rua.private-instance"
VERSION = 1
MAX_BYTES = 1_000_000


def read_bundle(path):
    path = Path(path)
    if path.stat().st_size > MAX_BYTES:
        raise ValueError("La copia privada supera el tamaño máximo permitido.")
    bundle = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(bundle, dict) or bundle.get("format") != FORMAT:
        raise ValueError("El archivo no es una copia privada de Rúa.")
    if bundle.get("version") != VERSION:
        raise ValueError("Versión de copia privada no compatible.")
    if not isinstance(bundle.get("instance"), dict) or not isinstance(bundle.get("profile"), dict):
        raise ValueError("La copia debe incluir los objetos instance y profile.")
    return bundle


def validate_bundle(bundle):
    # Reutiliza exactamente las validaciones del motor sin escribir en la
    # configuración activa ni tocar los archivos de destino.
    with tempfile.TemporaryDirectory(prefix="rua-profile-check-") as tmp:
        temp = Path(tmp)
        (temp / "instance.json").write_text(json.dumps(bundle["instance"]), encoding="utf-8")
        (temp / "profile.json").write_text(json.dumps(bundle["profile"]), encoding="utf-8")
        core._PROFILE_CACHE.clear()
        try:
            with patch.object(core, "CONFIG_DIR", temp):
                core.get_instance_config()
                core.get_profile()
        finally:
            core._PROFILE_CACHE.clear()


def atomic_write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.chmod(temporary, 0o600)
    os.replace(temporary, path)


def export_bundle(destination):
    bundle = {
        "format": FORMAT,
        "version": VERSION,
        "instance": core.get_instance_config(),
        "profile": core.get_profile(),
    }
    validate_bundle(bundle)
    atomic_write(Path(destination), bundle)
    return Path(destination)


def import_bundle(source, replace=False):
    bundle = read_bundle(source)
    validate_bundle(bundle)
    targets = [core.config_path("instance.json"), core.config_path("profile.json")]
    existing = [str(path) for path in targets if path.exists()]
    if existing and not replace:
        raise FileExistsError(
            "Ya existe configuración privada (" + ", ".join(existing) +
            "). Usa --replace para sustituirla."
        )
    atomic_write(targets[0], bundle["instance"])
    atomic_write(targets[1], bundle["profile"])
    core._PROFILE_CACHE.clear()
    return targets


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    export = sub.add_parser("export", help="crear una copia JSON privada")
    export.add_argument("destination", help="archivo JSON de destino")
    imp = sub.add_parser("import", help="restaurar una copia JSON privada")
    imp.add_argument("source", help="archivo JSON de origen")
    imp.add_argument("--replace", action="store_true", help="sustituir configuración privada existente")
    args = parser.parse_args(argv)
    if args.command == "export":
        path = export_bundle(args.destination)
        print(f"Copia privada exportada: {path}")
    else:
        paths = import_bundle(args.source, replace=args.replace)
        print("Configuración privada restaurada en:")
        for path in paths:
            print(f"  {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
