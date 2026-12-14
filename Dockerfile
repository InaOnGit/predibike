# Image unique PrediBike : ETL, entraînement, API données, API IA, application, MLflow, tests.
# La commande lancée est choisie par docker-compose.yml.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/src \
    PIP_NO_CACHE_DIR=1 \
    GIT_PYTHON_REFRESH=quiet \
    MLFLOW_DISABLE_AGENT_HINT=1 \
    STREAMLIT_THEME_BASE=light \
    STREAMLIT_THEME_PRIMARY_COLOR="#0B5D1E" \
    STREAMLIT_THEME_BACKGROUND_COLOR="#FFFFFF" \
    STREAMLIT_THEME_SECONDARY_BACKGROUND_COLOR="#F1F4F1" \
    STREAMLIT_THEME_TEXT_COLOR="#1A1A1A" \
    STREAMLIT_SERVER_HEADLESS=true \
    STREAMLIT_SERVER_PORT=8501 \
    STREAMLIT_SERVER_ADDRESS=0.0.0.0 \
    STREAMLIT_CLIENT_TOOLBAR_MODE=viewer \
    STREAMLIT_BROWSER_GATHER_USAGE_STATS=false

# libgomp1 : requis par LightGBM / XGBoost ; curl : healthchecks
RUN apt-get update \
 && apt-get install -y --no-install-recommends libgomp1 curl \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt

# Configuration Streamlit passée par variables d'environnement (ci-dessus) :
# l'image se construit même si le dossier caché .streamlit n'a pas été copié.
COPY pyproject.toml ./
COPY src ./src
COPY tests ./tests
COPY scripts ./scripts
COPY data/database ./data/database
COPY data/raw/web ./data/raw/web

# Utilisateur non-root (sécurité)
RUN useradd --create-home --uid 1000 predibike \
 && mkdir -p data/raw data/processed data/lake models logs /mlflow \
 && chown -R predibike:predibike /app /mlflow
USER predibike

EXPOSE 8000 8001 8501 5000
CMD ["uvicorn", "predibike.api_ia.main:app", "--host", "0.0.0.0", "--port", "8000"]
