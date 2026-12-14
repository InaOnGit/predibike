"""Génère les pages HTML "aménagements cyclables" des communes (data/raw/web).

Ces pages sont une copie hors-ligne et simplifiée des sites municipaux, servie par le
conteneur nginx "sites-municipaux" : le scraper les interroge en HTTP comme un vrai site.
Les formats sont volontairement hétérogènes (km / m, Oui / oui / X, dates FR / ISO)
pour illustrer le nettoyage (C3).
"""
from __future__ import annotations

import random
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "data" / "raw" / "web"
COMMUNES = [
    ("69123", "Lyon", "lyon", 3), ("69266", "Villeurbanne", "villeurbanne", 2),
    ("38185", "Grenoble", "grenoble", 3), ("42218", "Saint-Étienne", "saint-etienne", 1),
    ("74010", "Annecy", "annecy", 2), ("73065", "Chambéry", "chambery", 1),
    ("26362", "Valence", "valence", 1), ("01053", "Bourg-en-Bresse", "bourg-en-bresse", 1),
    ("69259", "Vénissieux", "venissieux", 1), ("38151", "Échirolles", "echirolles", 1),
]
TYPES = ["Piste cyclable", "Bande cyclable", "Voie verte", "Double-sens cyclable", "Zone de rencontre", "Couloir bus-vélo"]
VOIES = ["Rue de la République", "Avenue Jean Jaurès", "Quai du Rhône", "Boulevard Gambetta", "Cours Victor Hugo",
         "Rue Pasteur", "Avenue de la Gare", "Chemin des Écoles", "Rue Voltaire", "Place du Marché"]


def page(code, nom, slug, idx, total, rng):
    rows = []
    for _ in range(rng.randint(8, 14)):
        km = round(rng.uniform(0.2, 4.5), 2)
        longueur = f"{km} km".replace(".", ",") if rng.random() < 0.6 else f"{int(km * 1000)} m"
        zone30 = rng.choice(["Oui", "oui", "X", "Non", "non", ""])
        y = rng.randint(2010, 2024)
        mise = f"{rng.randint(1, 28):02d}/{rng.randint(1, 12):02d}/{y}" if rng.random() < 0.5 else f"{y}-{rng.randint(1, 12):02d}-01"
        rows.append(f"<tr><td>{rng.choice(TYPES)}</td><td>{rng.choice(VOIES)}</td><td>{longueur}</td>"
                    f"<td>{zone30}</td><td>{mise}</td></tr>")
    if rng.random() < 0.3:
        rows.append("<tr><td>Piste cyclable</td><td>donnée en cours de saisie</td></tr>")  # ligne corrompue
    nxt = f'<a rel="next" href="{slug}-{idx + 1}.html">Page suivante</a>' if idx < total else ""
    return f"""<!DOCTYPE html>
<html lang="fr"><head><meta charset="utf-8"><title>{nom} - Aménagements cyclables</title></head>
<body>
<header><p>Site officiel de la ville de {nom}</p></header>
<main>
<h1 data-insee="{code}">{nom} — Aménagements cyclables (page {idx}/{total})</h1>
<table class="amenagements">
<thead><tr><th>Type</th><th>Voie</th><th>Longueur</th><th>Zone 30</th><th>Mise en service</th></tr></thead>
<tbody>
{chr(10).join(rows)}
</tbody>
</table>
<nav>{nxt}</nav>
</main>
</body></html>
"""


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    rng = random.Random(2024)
    for code, nom, slug, pages in COMMUNES:
        for i in range(1, pages + 1):
            name = f"{slug}.html" if i == 1 else f"{slug}-{i}.html"
            (OUT / name).write_text(page(code, nom, slug, i, pages, rng), encoding="utf-8")
    index = "".join(f'<li><a href="{s}.html">{n}</a></li>' for _, n, s, _ in COMMUNES)
    (OUT / "index.html").write_text(
        f'<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><title>Sites municipaux</title></head>'
        f"<body><h1>Pages aménagements cyclables</h1><ul>{index}</ul></body></html>", encoding="utf-8")
    print(f"Pages générées dans {OUT}")


if __name__ == "__main__":
    main()
