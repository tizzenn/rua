#!/usr/bin/env python3
"""Exporta los datos públicos de Rúa para su publicación estática."""

import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

# El filtrado de actividades debe utilizar la fecha local de Rúa.
os.environ["TZ"] = "Europe/Madrid"
time.tzset()

import core

ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "public" / "data"


def write_json(filename, data):
    OUTPUT.mkdir(parents=True, exist_ok=True)
    destination = OUTPUT / filename
    temporary = destination.with_suffix(".json.tmp")

    temporary.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    temporary.replace(destination)


def export():
    core.init_db()

    # Solo campos necesarios para el cliente público.
    allowed_fields = {
        "id", "title", "description", "municipality",
        "venue", "address", "starts_at", "ends_at",
        "announced_at", "registration_opens_at",
        "event_type", "status", "verification",
        "source_name", "source_url", "ticket_url",
        "category_ids", "categories", "entities", "sources",
    }

    activities = core.get_activities(limit=1000)
    public_activities = [
        {key: value for key, value in activity.items() if key in allowed_fields}
        for activity in activities
    ]

    categories = core.get_categories()

    config = core.get_instance_config()
    # No publicar centros, municipios, radios ni modo geográfico privados.
    public_instance = {
        "name": "Rúa",
        "description": "Agenda local abierta y autogestionada",
        "timezone": config.get("timezone", "Europe/Madrid"),
    }

    # Nunca exponer mensajes de error internos ni datos de ejecución privados.
    source_fields = (
        "name", "type", "enabled", "status", "last_checked",
        "fetched", "inserted", "updated", "skipped", "disabled_reason",
    )
    sources = [
        {key: source.get(key) for key in source_fields}
        for source in core.get_source_status()
    ]

    updated_at = datetime.now(timezone.utc).isoformat(timespec="seconds")

    write_json("activities.json", {
        "activities": public_activities,
        "count": len(public_activities),
    })
    write_json("categories.json", {"categories": categories})
    write_json("instance.json", public_instance)
    write_json("status.json", {
        "updated_at": updated_at,
        "activity_count": len(public_activities),
        "source_count": len(sources),
        "sources": sources,
    })

    print(f"Exportadas {len(public_activities)} actividades.")
    print(f"Exportadas {len(categories)} categorías.")
    print(f"Exportadas {len(sources)} fuentes.")
    print(f"Directorio: {OUTPUT}")


if __name__ == "__main__":
    export()
