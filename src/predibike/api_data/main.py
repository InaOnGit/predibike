"""C5 - API REST de mise à disposition du jeu de données PrediBike.

Documentation OpenAPI : http://localhost:8001/docs
Toutes les routes de données sont protégées par jeton JWT (OAuth2 password flow).
"""
from __future__ import annotations

from contextlib import asynccontextmanager
from datetime import date

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel, ConfigDict
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from predibike.database.models import Accident, AmenagementCyclable, Commune, MeteoJournaliere
from predibike.database.session import get_db
from predibike.monitoring import instrument
from predibike.security import authenticate, bootstrap_admin, create_access_token, decode_token


@asynccontextmanager
async def lifespan(_app: FastAPI):
    bootstrap_admin()
    yield


app = FastAPI(
    title="PrediBike - API Données",
    lifespan=lifespan,
    version="1.0.0",
    description="Accès REST aux données accidents vélo, communes, météo et aménagements cyclables (Rhône-Alpes).",
)
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:8501"], allow_methods=["GET", "POST"], allow_headers=["*"])
instrument(app, "api_data")


# ----------------------------------------------------------------- schémas de sortie
class CommuneOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    code_insee: str
    nom: str
    code_dep: str
    population: int | None
    superficie_km2: float | None
    densite_hab_km2: float | None
    latitude: float | None
    longitude: float | None


class AccidentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    num_acc: str
    date_accident: date
    heure: int | None
    code_insee: str
    lum: int | None
    atm: int | None
    agg: int | None
    catr: int | None
    vosp: int | None
    vma: int | None
    latitude: float | None
    longitude: float | None
    grave: int


class AmenagementOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id_amenagement: int
    code_insee: str
    type_amenagement: str
    annee_mesure: int
    longueur_km: float | None


class MeteoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    code_dep: str
    date: date
    temperature_moy: float | None
    precipitations_mm: float | None
    vent_max_kmh: float | None


class StatsCommune(BaseModel):
    code_insee: str
    nom: str
    population: int | None
    nb_accidents_velo: int
    nb_accidents_graves: int
    accidents_pour_10k_hab: float | None
    km_amenagements: float
    annee_amenagements: int | None = None
    accidents_par_annee: dict[int, int]


class Page(BaseModel):
    total: int
    limit: int
    offset: int


class AccidentPage(Page):
    items: list[AccidentOut]


# ----------------------------------------------------------------- routes
@app.get("/health", tags=["système"])
def health():
    return {"status": "ok", "service": "api_data"}


@app.post("/auth/token", tags=["authentification"])
def login(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = authenticate(db, form.username, form.password)
    if not user:
        raise HTTPException(status_code=401, detail="Identifiants invalides")
    return {"access_token": create_access_token(user), "token_type": "bearer"}


def _derniere_annee_amenagements(db: Session) -> int | None:
    """Année du relevé d'aménagements le plus récent (la table contient plusieurs années)."""
    return db.scalar(select(func.max(AmenagementCyclable.annee_mesure)))


@app.get("/communes", response_model=list[CommuneOut], tags=["communes"])
def list_communes(
    code_dep: str | None = Query(None, min_length=2, max_length=3),
    nom: str | None = Query(None, max_length=60, description="Recherche partielle sur le nom"),
    min_population: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=5000),
    db: Session = Depends(get_db),
    _: dict = Depends(decode_token),
):
    stmt = select(Commune).where(Commune.population >= min_population)
    if code_dep:
        stmt = stmt.where(Commune.code_dep == code_dep)
    if nom:
        stmt = stmt.where(Commune.nom.ilike(f"%{nom}%"))
    return db.scalars(stmt.order_by(Commune.population.desc()).limit(limit)).all()


@app.get("/communes/{code_insee}", response_model=CommuneOut, tags=["communes"])
def get_commune(code_insee: str, db: Session = Depends(get_db), _: dict = Depends(decode_token)):
    commune = db.get(Commune, code_insee)
    if not commune:
        raise HTTPException(status_code=404, detail="Commune inconnue")
    return commune


@app.get("/communes/{code_insee}/stats", response_model=StatsCommune, tags=["communes"])
def commune_stats(code_insee: str, db: Session = Depends(get_db), _: dict = Depends(decode_token)):
    commune = db.get(Commune, code_insee)
    if not commune:
        raise HTTPException(status_code=404, detail="Commune inconnue")
    nb, graves = db.execute(
        select(func.count(Accident.num_acc), func.coalesce(func.sum(Accident.grave), 0)).where(Accident.code_insee == code_insee)
    ).one()
    annee_am = _derniere_annee_amenagements(db)
    km = db.scalar(
        select(func.coalesce(func.sum(AmenagementCyclable.longueur_km), 0))
        .where(AmenagementCyclable.code_insee == code_insee, AmenagementCyclable.annee_mesure == annee_am)
    )
    annee = func.extract("year", Accident.date_accident)
    par_annee = db.execute(
        select(annee, func.count()).where(Accident.code_insee == code_insee).group_by(annee).order_by(annee)
    ).all()
    return StatsCommune(
        code_insee=code_insee, nom=commune.nom, population=commune.population,
        nb_accidents_velo=nb, nb_accidents_graves=int(graves),
        accidents_pour_10k_hab=round(1e4 * nb / commune.population, 2) if commune.population else None,
        km_amenagements=float(km), annee_amenagements=annee_am, accidents_par_annee={int(a): int(c) for a, c in par_annee},
    )


@app.get("/accidents", response_model=AccidentPage, tags=["accidents"])
def list_accidents(
    code_insee: str | None = None,
    annee: int | None = Query(None, ge=2005, le=2100),
    grave: bool | None = None,
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    _: dict = Depends(decode_token),
):
    stmt = select(Accident)
    if code_insee:
        stmt = stmt.where(Accident.code_insee == code_insee)
    if annee:
        stmt = stmt.where(Accident.date_accident.between(date(annee, 1, 1), date(annee, 12, 31)))
    if grave is not None:
        stmt = stmt.where(Accident.grave == int(grave))
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    items = db.scalars(stmt.order_by(Accident.date_accident.desc()).limit(limit).offset(offset)).all()
    return AccidentPage(total=total, limit=limit, offset=offset, items=items)


@app.get("/amenagements", response_model=list[AmenagementOut], tags=["aménagements"])
def list_amenagements(
    code_insee: str | None = None,
    annee: int | None = Query(None, ge=2000, le=2100, description="Année de mesure (défaut : la plus récente)"),
    db: Session = Depends(get_db),
    _: dict = Depends(decode_token),
):
    stmt = select(AmenagementCyclable).where(AmenagementCyclable.annee_mesure == (annee or _derniere_annee_amenagements(db)))
    if code_insee:
        stmt = stmt.where(AmenagementCyclable.code_insee == code_insee)
    return db.scalars(stmt.order_by(AmenagementCyclable.code_insee, AmenagementCyclable.type_amenagement).limit(2000)).all()


@app.get("/meteo/{code_dep}", response_model=list[MeteoOut], tags=["météo"])
def get_meteo(
    code_dep: str,
    debut: date = Query(...),
    fin: date = Query(...),
    db: Session = Depends(get_db),
    _: dict = Depends(decode_token),
):
    if (fin - debut).days > 366:
        raise HTTPException(status_code=422, detail="Période limitée à 1 an")
    stmt = select(MeteoJournaliere).where(
        MeteoJournaliere.code_dep == code_dep, MeteoJournaliere.date.between(debut, fin)
    ).order_by(MeteoJournaliere.date)
    return db.scalars(stmt).all()
