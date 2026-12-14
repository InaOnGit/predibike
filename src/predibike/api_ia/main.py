"""C9 - API REST exposant le modèle de prédiction du risque d'accident vélo.

Documentation OpenAPI : http://localhost:8000/docs
- POST /predict            : variables brutes -> probabilité d'accident grave + score de risque
- POST /predict/lieu       : commune + contexte -> score, niveau et recommandations d'aménagement
- POST /feedback/{id}      : retour utilisateur (feedback loop MLOps)
- GET  /model/info         : version et métriques du modèle servi
- GET  /metrics            : métriques Prometheus (C11)
"""
from __future__ import annotations

import json
import time
from collections import deque
from contextlib import asynccontextmanager
from datetime import date as date_type

import pandas as pd
from fastapi import Depends, FastAPI, HTTPException
from fastapi.security import OAuth2PasswordRequestForm
from prometheus_client import Counter, Gauge, Histogram
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from predibike import config
from predibike.database.models import AmenagementCyclable, Commune, MeteoJournaliere, Prediction
from predibike.database.session import get_db
from predibike.logging_config import get_logger
from predibike.ml.monitoring_stats import compute_drift
from predibike.ml.predict import ModelService
from predibike.ml.recommendations import recommend
from predibike.monitoring import instrument
from predibike.security import authenticate, bootstrap_admin, create_access_token, decode_token

log = get_logger("predibike.api_ia")

# ----------------------------------------------------------------- métriques modèle (C11)
PREDICTIONS = Counter("predibike_predictions_total", "Nombre de prédictions", ["niveau", "model_version"])
PREDICTION_ERRORS = Counter("predibike_prediction_errors_total", "Erreurs d'inférence")
INFERENCE_TIME = Histogram("predibike_inference_seconds", "Durée d'inférence du modèle",
                           buckets=(0.001, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5))
PROBA_HIST = Histogram("predibike_proba_grave", "Distribution des probabilités prédites",
                       buckets=[i / 10 for i in range(1, 11)])
SCORE_GAUGE = Gauge("predibike_last_risk_score", "Dernier score de risque calculé")
DRIFT_PSI = Gauge("predibike_drift_psi", "PSI (dérive) par variable sur les 200 dernières prédictions", ["feature"])
MODEL_INFO = Gauge("predibike_model_info", "Modèle actuellement servi", ["version", "source"])
FEEDBACK = Counter("predibike_feedback_total", "Retours utilisateurs", ["utile"])

model_service = ModelService()
recent_inputs: deque = deque(maxlen=200)
recent_probas: deque = deque(maxlen=200)


def _load_model() -> None:
    MODEL_INFO.clear()
    model_service.__init__()
    model_service.load()
    MODEL_INFO.labels(model_service.version, str(model_service.source)).set(1)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    bootstrap_admin()
    _load_model()
    yield


app = FastAPI(
    title="PrediBike - API IA",
    version="1.0.0",
    description="Score de risque d'accident vélo et recommandations d'aménagement (XGBoost / LightGBM).",
    lifespan=lifespan,
)
instrument(app, "api_ia")


# ----------------------------------------------------------------- schémas
class Features(BaseModel):
    heure: int = Field(..., ge=0, le=23, description="Heure (0-23)")
    mois: int = Field(..., ge=1, le=12)
    jour_semaine: int = Field(..., ge=0, le=6, description="0 = lundi")
    lum: int = Field(1, ge=1, le=5, description="Luminosité BAAC (1 = plein jour)")
    atm: int = Field(1, ge=1, le=9, description="Conditions atmosphériques BAAC")
    surf: int = Field(1, ge=1, le=9, description="État de la surface BAAC")
    agg: int = Field(2, ge=1, le=2, description="1 = hors agglomération, 2 = en agglomération")
    intersection: int = Field(1, ge=1, le=9, description="Type d'intersection BAAC (variable int)")
    catr: int = Field(4, ge=1, le=9, description="Catégorie de route BAAC")
    circ: int | None = Field(2, ge=1, le=4)
    nbv: int | None = Field(2, ge=0, le=12)
    vosp: int = Field(0, ge=0, le=3, description="Voie réservée (0 = aucune, 1 = piste, 2 = bande)")
    prof: int | None = Field(1, ge=1, le=4)
    plan: int | None = Field(1, ge=1, le=4)
    infra: int | None = Field(0, ge=0, le=9)
    situ: int | None = Field(1, ge=0, le=8)
    vma: int = Field(50, ge=5, le=130, description="Vitesse maximale autorisée")
    temperature_moy: float | None = Field(None, ge=-30, le=45)
    precipitations_mm: float | None = Field(None, ge=0, le=300)
    vent_max_kmh: float | None = Field(None, ge=0, le=200)
    densite_hab_km2: float | None = Field(None, ge=0)
    km_amenagements_10k_hab: float | None = Field(None, ge=0)
    nb_types_amenagements: float | None = Field(None, ge=0, le=7)
    part_securise: float | None = Field(None, ge=0, le=1)


class LieuRequest(BaseModel):
    code_insee: str = Field(..., min_length=5, max_length=5, examples=["69123"])
    date: date_type = Field(..., examples=["2024-06-14"])
    heure: int = Field(..., ge=0, le=23)
    lum: int = Field(1, ge=1, le=5)
    atm: int = Field(1, ge=1, le=9)
    surf: int = Field(1, ge=1, le=9)
    agg: int = Field(2, ge=1, le=2)
    intersection: int = Field(1, ge=1, le=9, description="Type d'intersection BAAC (variable int)")
    catr: int = Field(4, ge=1, le=9)
    vosp: int = Field(0, ge=0, le=3)
    vma: int = Field(50, ge=5, le=130)
    temperature_moy: float | None = Field(None, ge=-30, le=45)
    precipitations_mm: float | None = Field(None, ge=0, le=300)
    vent_max_kmh: float | None = Field(None, ge=0, le=200)


class PredictionOut(BaseModel):
    proba_grave: float
    score_risque: int
    niveau: str
    alerte_gravite: bool
    version_modele: str


class Recommandation(BaseModel):
    titre: str
    detail: str
    cout: str
    priorite: int


class LieuOut(PredictionOut):
    id_prediction: int | None
    commune: str
    recommandations: list[Recommandation]
    variables: dict


class FeedbackIn(BaseModel):
    utile: bool
    commentaire: str | None = Field(None, max_length=500)


# ----------------------------------------------------------------- logique
def _to_model_vars(data: dict) -> dict:
    """Le champ API 'intersection' correspond à la variable BAAC 'int' (mot réservé Python)."""
    data = dict(data)
    if "intersection" in data:
        data["int"] = data.pop("intersection")
    return data


def _infer(records: list[dict]) -> list[dict]:
    if not model_service.ready:
        raise HTTPException(status_code=503, detail="Modèle indisponible")
    start = time.perf_counter()
    try:
        results = model_service.predict(records)
    except Exception as exc:
        PREDICTION_ERRORS.inc()
        log.exception("Erreur d'inférence")
        raise HTTPException(status_code=500, detail="Erreur lors de la prédiction") from exc
    INFERENCE_TIME.observe(time.perf_counter() - start)
    for rec, res in zip(records, results, strict=False):
        PREDICTIONS.labels(res["niveau"], model_service.version).inc()
        PROBA_HIST.observe(res["proba_grave"])
        SCORE_GAUGE.set(res["score_risque"])
        recent_inputs.append(rec)
        recent_probas.append(res["proba_grave"])
        res["version_modele"] = model_service.version
    _update_drift()
    return results


def _update_drift() -> None:
    if model_service.reference and len(recent_probas) >= 30:
        for feature, value in compute_drift(model_service.reference, pd.DataFrame(list(recent_inputs)), list(recent_probas)).items():
            DRIFT_PSI.labels(feature).set(round(value, 4))


def _context_from_db(db: Session, req: LieuRequest) -> tuple[Commune, dict]:
    commune = db.get(Commune, req.code_insee)
    if not commune:
        raise HTTPException(status_code=404, detail="Commune inconnue")
    # Situation actuelle : relevé le plus récent des aménagements de la commune (BNAC)
    annee = db.scalar(select(func.max(AmenagementCyclable.annee_mesure)))
    lignes = db.execute(
        select(AmenagementCyclable.type_amenagement, AmenagementCyclable.longueur_km)
        .where(AmenagementCyclable.code_insee == req.code_insee, AmenagementCyclable.annee_mesure == annee)
    ).all()
    km = sum(float(longueur) for _, longueur in lignes)
    km_securise = sum(float(longueur) for typ, longueur in lignes if typ in config.TYPES_SECURISES)
    meteo = {}
    if req.temperature_moy is None:  # météo historique moyenne du mois dans le département
        mois = func.extract("month", MeteoJournaliere.date)
        row = db.execute(
            select(func.avg(MeteoJournaliere.temperature_moy), func.avg(MeteoJournaliere.precipitations_mm),
                   func.avg(MeteoJournaliere.vent_max_kmh))
            .where(MeteoJournaliere.code_dep == commune.code_dep, mois == req.date.month)
        ).one()
        meteo = dict(zip(("temperature_moy", "precipitations_mm", "vent_max_kmh"), [float(v) if v is not None else None for v in row], strict=False))
    pop = commune.population or 1
    ctx = {
        "densite_hab_km2": float(commune.densite_hab_km2 or 0),
        "km_amenagements_10k_hab": round(float(km) / (pop / 10_000), 3),
        "nb_types_amenagements": len({typ for typ, _ in lignes}),
        "part_securise": round(km_securise / km, 3) if km else 0.0,
        **meteo,
    }
    return commune, ctx


# ----------------------------------------------------------------- routes
@app.get("/health", tags=["système"])
def health():
    return {"status": "ok" if model_service.ready else "degraded", "model_version": model_service.version}


@app.post("/auth/token", tags=["authentification"])
def login(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = authenticate(db, form.username, form.password)
    if not user:
        raise HTTPException(status_code=401, detail="Identifiants invalides")
    return {"access_token": create_access_token(user), "token_type": "bearer"}


@app.get("/model/info", tags=["modèle"])
def model_info(_: dict = Depends(decode_token)):
    return {"version": model_service.version, "famille": model_service.family, "source": model_service.source,
            "seuil_decision": model_service.threshold}


@app.post("/model/reload", tags=["modèle"])
def model_reload(token: dict = Depends(decode_token)):
    """Recharge le modèle 'champion' du registry après un nouvel entraînement (rôle admin)."""
    if token.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Réservé aux administrateurs")
    _load_model()
    return {"version": model_service.version, "source": model_service.source}


@app.post("/predict", response_model=list[PredictionOut], tags=["prédiction"])
def predict(items: list[Features], _: dict = Depends(decode_token)):
    if not 1 <= len(items) <= 500:
        raise HTTPException(status_code=422, detail="Entre 1 et 500 observations par appel")
    return _infer([_to_model_vars(i.model_dump()) for i in items])


@app.post("/predict/lieu", response_model=LieuOut, tags=["prédiction"])
def predict_lieu(req: LieuRequest, db: Session = Depends(get_db), token: dict = Depends(decode_token)):
    commune, ctx = _context_from_db(db, req)
    features = _to_model_vars(req.model_dump(exclude={"code_insee", "date"}, exclude_none=True))
    features.update({k: v for k, v in ctx.items() if k not in features})
    features.update({"mois": req.date.month, "jour_semaine": req.date.weekday()})
    res = _infer([features])[0]
    reco = recommend(features, res["score_risque"])
    pred = Prediction(
        code_insee=req.code_insee, id_utilisateur=int(token["sub"]), variables=json.dumps(features),
        proba_grave=res["proba_grave"], score_risque=res["score_risque"], version_modele=res["version_modele"],
    )
    db.add(pred)
    db.commit()
    log.info("prediction lieu", extra={"event": "prediction", "score": res["score_risque"], "model_version": res["version_modele"]})
    return LieuOut(**res, id_prediction=pred.id_prediction, commune=commune.nom, recommandations=reco, variables=features)


@app.post("/feedback/{id_prediction}", tags=["feedback"])
def feedback(id_prediction: int, body: FeedbackIn, db: Session = Depends(get_db), token: dict = Depends(decode_token)):
    pred = db.get(Prediction, id_prediction)
    if not pred or pred.id_utilisateur != int(token["sub"]):
        raise HTTPException(status_code=404, detail="Prédiction introuvable")
    pred.feedback_utile, pred.feedback_commentaire = body.utile, body.commentaire
    db.commit()
    FEEDBACK.labels(str(body.utile).lower()).inc()
    return {"status": "enregistré"}
