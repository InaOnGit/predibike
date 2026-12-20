"""C1 - Extraction automatisée depuis des PAGES WEB (scraping).

Ce scraper est testé mais n'est plus branché au pipeline : la source d'aménagements est la BNAC (extract_amenagements.py).

Chaque page "aménagements cyclables" d'une commune contient :
  - un titre <h1 data-insee="..."> identifiant la commune,
  - un tableau <table class="amenagements"> (type, voie, longueur, zone 30, mise en service),
  - éventuellement un lien <a rel="next"> vers la page suivante (pagination suivie automatiquement).

Les sources sont des URL http(s) ou des fichiers HTML locaux (pages de test de data/raw/web).
"""
from __future__ import annotations

import time
from datetime import date
from pathlib import Path
from urllib.parse import urljoin

import pandas as pd
import requests
from bs4 import BeautifulSoup

from predibike import config
from predibike.logging_config import get_logger

log = get_logger("predibike.etl")
HEADERS = {"User-Agent": "PrediBikeBot/1.0 (projet pedagogique; contact: equipe@predibike.fr)"}


def fetch_html(source: str) -> str:
    if source.startswith(("http://", "https://")):
        resp = requests.get(source, headers=HEADERS, timeout=20)
        resp.raise_for_status()
        resp.encoding = resp.apparent_encoding
        time.sleep(0.2)  # politesse envers le serveur
        return resp.text
    return Path(source).read_text(encoding="utf-8")


def parse_page(html: str, source: str) -> tuple[list[dict], str | None]:
    soup = BeautifulSoup(html, "html.parser")
    h1 = soup.find("h1", attrs={"data-insee": True})
    code_insee = h1["data-insee"] if h1 else None
    rows = []
    table = soup.find("table", class_="amenagements")
    if table:
        headers = [th.get_text(strip=True).lower() for th in table.find("thead").find_all("th")]
        for tr in table.find("tbody").find_all("tr"):
            cells = [td.get_text(" ", strip=True) for td in tr.find_all("td")]
            if len(cells) != len(headers):
                continue  # ligne corrompue
            row = dict(zip(headers, cells, strict=False))
            row.update({"code_insee": code_insee, "source_url": source, "date_collecte": date.today().isoformat()})
            rows.append(row)
    nxt = soup.find("a", rel="next")
    next_source = None
    if nxt and nxt.get("href"):
        if source.startswith("http"):
            next_source = urljoin(source, nxt["href"])
        else:
            next_source = str(Path(source).parent / nxt["href"])
    return rows, next_source


def scrape(sources: list[str] | None = None) -> pd.DataFrame:
    sources = sources or config.SCRAPING_SOURCES
    all_rows: list[dict] = []
    seen: set[str] = set()
    for start in sources:
        current: str | None = start
        while current and current not in seen:
            seen.add(current)
            try:
                rows, current = parse_page(fetch_html(current), current)
                all_rows.extend(rows)
            except (requests.RequestException, OSError) as exc:
                log.warning(f"Scraping impossible pour {current} : {exc}")
                break
    df = pd.DataFrame(all_rows)
    log.info(f"Scraping : {len(df)} aménagements collectés sur {len(seen)} pages")
    return df


if __name__ == "__main__":
    out = scrape()
    out.to_csv(config.RAW_DIR / "amenagements_scrapes.csv", index=False)
    print(out.head(10))
