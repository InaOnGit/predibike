"""Configuration centralisée de PrediBike (lue depuis les variables d'environnement / .env)."""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parents[2]
load_dotenv(ROOT_DIR / ".env")

DATA_DIR = ROOT_DIR / "data"
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"
LAKE_DIR = DATA_DIR / "lake"
MODELS_DIR = ROOT_DIR / "models"
LOGS_DIR = ROOT_DIR / "logs"

for _d in (RAW_DIR, PROCESSED_DIR, LAKE_DIR, MODELS_DIR, LOGS_DIR):
    _d.mkdir(parents=True, exist_ok=True)

# Périmètre : départements de l'ex-région Rhône-Alpes
DEPARTEMENTS = {
    "01": ("Ain", 46.2052, 5.2255),            # Bourg-en-Bresse
    "07": ("Ardèche", 44.7353, 4.5986),        # Privas
    "26": ("Drôme", 44.9334, 4.8924),          # Valence
    "38": ("Isère", 45.1885, 5.7245),          # Grenoble
    "42": ("Loire", 45.4397, 4.3872),          # Saint-Étienne
    "69": ("Rhône", 45.7640, 4.8357),          # Lyon
    "73": ("Savoie", 45.5646, 5.9178),         # Chambéry
    "74": ("Haute-Savoie", 45.8992, 6.1294),   # Annecy
}

BAAC_DATASET_ID = os.getenv("BAAC_DATASET_ID", "53698f4ca3a729239d2036df")
_years = os.getenv("BAAC_YEARS", "2020-2024")
if "-" in _years:
    _a, _b = _years.split("-")
    BAAC_YEARS = list(range(int(_a), int(_b) + 1))
else:
    BAAC_YEARS = [int(y) for y in _years.split(",")]

# "auto" : vraies données si le réseau répond, sinon jeu synthétique ; "synthetic" : forcé (CI)
DATA_MODE = os.getenv("DATA_MODE", "auto")
# Repli sur des données FICTIVES quand une source réelle est injoignable : désactivé par défaut,
# pour ne jamais entraîner ni présenter un modèle sur des données inventées sans le savoir.
# (le mode DATA_MODE=synthetic, réservé aux tests et à la CI, reste explicite.)
ALLOW_SYNTHETIC_FALLBACK = os.getenv("ALLOW_SYNTHETIC_FALLBACK", "false").lower() == "true"

# Codes BAAC « catv » retenus comme cyclistes : 01 = bicyclette, 80 = vélo à assistance électrique (VAE)
CATV_VELO = ("1", "80")

# Aménagements cyclables : BNAC (Base nationale des aménagements cyclables), niveau commune,
# diffusée sur data.gouv.fr (indicateur « linéaire cyclable pour 1000 habitants »).
AMENAGEMENTS_DATASET = "lineaire-cyclable-pour-1000-habitants"
AMENAGEMENTS_URL = f"https://www.data.gouv.fr/datasets/{AMENAGEMENTS_DATASET}"
AMENAGEMENTS_DIR = RAW_DIR / "amenagements"
AMENAGEMENTS_CSV = AMENAGEMENTS_DIR / f"{AMENAGEMENTS_DATASET}-commune.csv"
# Types « sécurisés » (séparés de la circulation) : définition de l'indicateur national
TYPES_SECURISES = ("pistes cyclables", "voies vertes")

DATABASE_URL = os.getenv(
    "DATABASE_URL", "postgresql+psycopg2://predibike:predibike@localhost:5432/predibike"
)
INSEE_SOURCE_DB = RAW_DIR / "insee" / f"insee_communes_{DATA_MODE}.sqlite"

MLFLOW_TRACKING_URI = os.getenv("MLFLOW_TRACKING_URI", "http://localhost:5000")
MLFLOW_EXPERIMENT = os.getenv("MLFLOW_EXPERIMENT", "predibike-risque-velo")
MODEL_NAME = os.getenv("MODEL_NAME", "predibike-model")
MODEL_ALIAS = os.getenv("MODEL_ALIAS", "champion")
LOCAL_MODEL_PATH = MODELS_DIR / "model.joblib"
REFERENCE_STATS_PATH = MODELS_DIR / "reference_stats.json"

# Seuils de validation du modèle (C12 / C13)
MIN_ROC_AUC = float(os.getenv("MIN_ROC_AUC", "0.60"))
MIN_F1 = float(os.getenv("MIN_F1", "0.30"))

# Sécurité
JWT_SECRET = os.getenv("JWT_SECRET", "change-me-in-production-please-32chars")
JWT_ALGORITHM = "HS256"
JWT_EXPIRE_MINUTES = int(os.getenv("JWT_EXPIRE_MINUTES", "60"))
ADMIN_EMAIL = os.getenv("ADMIN_EMAIL", "admin@predibike.fr")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "PrediBike2024!")

API_DATA_URL = os.getenv("API_DATA_URL", "http://localhost:8001")
API_IA_URL = os.getenv("API_IA_URL", "http://localhost:8000")

# Sources du scraper (non branché au pipeline) : pages "aménagements cyclables" de communes.
# Par défaut, pages HTML de test de data/raw/web (aucune donnée réelle) : voir scrape_amenagements.py.
SCRAPING_SOURCES = [
    s.strip()
    for s in os.getenv("SCRAPING_SOURCES", "").split(",")
    if s.strip()
] or sorted(str(p) for p in (RAW_DIR / "web").glob("*.html"))
