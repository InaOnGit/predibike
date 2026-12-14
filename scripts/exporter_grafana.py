"""Exporte en PNG chaque panneau du dashboard Grafana PrediBike + le dashboard complet.

Usage (dans Docker) :  docker compose run --rm export-grafana
Les images sont écrites dans le dossier captures/grafana du projet.
"""
from __future__ import annotations

import os
import re
import unicodedata
from pathlib import Path

import requests

GRAFANA = os.getenv("GRAFANA_URL", "http://grafana:3000")
AUTH = (os.getenv("GRAFANA_USER", "admin"), os.getenv("GRAFANA_PASSWORD", "admin"))
UID = "predibike-monitoring"
OUT = Path(__file__).resolve().parents[1] / "captures" / "grafana"
PERIODE = {"from": "now-1h", "to": "now", "tz": "Europe/Paris", "orgId": 1}


def slug(text: str) -> str:
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-zA-Z0-9]+", "_", text).strip("_").lower()


def render(path: str, params: dict, target: Path) -> None:
    resp = requests.get(f"{GRAFANA}{path}", params={**PERIODE, **params}, auth=AUTH, timeout=120)
    resp.raise_for_status()
    if not resp.headers.get("content-type", "").startswith("image"):
        raise RuntimeError(f"Grafana n'a pas renvoyé d'image : {resp.text[:200]}")
    target.write_bytes(resp.content)
    print(f"OK  {target.name}")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    dash = requests.get(f"{GRAFANA}/api/dashboards/uid/{UID}", auth=AUTH, timeout=30).json()["dashboard"]
    panels = [p for p in dash["panels"] if p["type"] != "row"]
    for i, p in enumerate(panels, start=1):
        render(f"/render/d-solo/{UID}/x", {"panelId": p["id"], "width": 1200, "height": 600, "theme": "light"},
               OUT / f"{i:02d}_{slug(p['title'])}.png")
    render(f"/render/d/{UID}/x", {"width": 1600, "height": 2400, "kiosk": "", "theme": "light"},
           OUT / "00_dashboard_complet.png")
    print(f"{len(panels) + 1} images dans {OUT}")


if __name__ == "__main__":
    main()
