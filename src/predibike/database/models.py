"""Mapping ORM (SQLAlchemy) des tables du MPD (data/database/mpd_predibike.sql).

Les colonnes géométriques PostGIS (geom) sont calculées par PostgreSQL et ne sont pas mappées,
ce qui permet aussi d'exécuter les tests sur SQLite.
"""
from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, Integer, Numeric, SmallInteger, String, Text, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class Departement(Base):
    __tablename__ = "departement"
    code_dep: Mapped[str] = mapped_column(String(3), primary_key=True)
    nom: Mapped[str] = mapped_column(String(80))
    latitude_station: Mapped[float | None] = mapped_column(Float)
    longitude_station: Mapped[float | None] = mapped_column(Float)


class Commune(Base):
    __tablename__ = "commune"
    code_insee: Mapped[str] = mapped_column(String(5), primary_key=True)
    nom: Mapped[str] = mapped_column(String(120))
    code_dep: Mapped[str] = mapped_column(ForeignKey("departement.code_dep"))
    population: Mapped[int | None] = mapped_column(Integer)
    superficie_km2: Mapped[float | None] = mapped_column(Numeric(10, 2))
    densite_hab_km2: Mapped[float | None] = mapped_column(Numeric(10, 1))
    latitude: Mapped[float | None] = mapped_column(Float)
    longitude: Mapped[float | None] = mapped_column(Float)


class AmenagementCyclable(Base):
    """Km d'aménagements cyclables d'une commune, par type et par année de mesure (BNAC)."""

    __tablename__ = "amenagement_cyclable"
    id_amenagement: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code_insee: Mapped[str] = mapped_column(ForeignKey("commune.code_insee"))
    type_amenagement: Mapped[str] = mapped_column(String(60))
    annee_mesure: Mapped[int] = mapped_column(SmallInteger)
    longueur_km: Mapped[float | None] = mapped_column(Numeric(8, 3))
    source_url: Mapped[str | None] = mapped_column(Text)
    date_collecte: Mapped[date | None] = mapped_column(Date)


class MeteoJournaliere(Base):
    __tablename__ = "meteo_journaliere"
    id_meteo: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code_dep: Mapped[str] = mapped_column(ForeignKey("departement.code_dep"))
    date: Mapped[date] = mapped_column(Date)
    temperature_moy: Mapped[float | None] = mapped_column(Numeric(4, 1))
    precipitations_mm: Mapped[float | None] = mapped_column(Numeric(6, 1))
    vent_max_kmh: Mapped[float | None] = mapped_column(Numeric(5, 1))


class Accident(Base):
    __tablename__ = "accident"
    num_acc: Mapped[str] = mapped_column(String(20), primary_key=True)
    date_accident: Mapped[date] = mapped_column(Date)
    heure: Mapped[int | None] = mapped_column(SmallInteger)
    code_insee: Mapped[str] = mapped_column(ForeignKey("commune.code_insee"))
    code_dep: Mapped[str] = mapped_column(ForeignKey("departement.code_dep"))
    lum: Mapped[int | None] = mapped_column(SmallInteger)
    agg: Mapped[int | None] = mapped_column(SmallInteger)
    int_: Mapped[int | None] = mapped_column("int", SmallInteger)
    atm: Mapped[int | None] = mapped_column(SmallInteger)
    col: Mapped[int | None] = mapped_column(SmallInteger)
    catr: Mapped[int | None] = mapped_column(SmallInteger)
    circ: Mapped[int | None] = mapped_column(SmallInteger)
    nbv: Mapped[int | None] = mapped_column(SmallInteger)
    vosp: Mapped[int | None] = mapped_column(SmallInteger)
    prof: Mapped[int | None] = mapped_column(SmallInteger)
    plan: Mapped[int | None] = mapped_column(SmallInteger)
    surf: Mapped[int | None] = mapped_column(SmallInteger)
    infra: Mapped[int | None] = mapped_column(SmallInteger)
    situ: Mapped[int | None] = mapped_column(SmallInteger)
    vma: Mapped[int | None] = mapped_column(SmallInteger)
    latitude: Mapped[float | None] = mapped_column(Float)
    longitude: Mapped[float | None] = mapped_column(Float)
    grave: Mapped[int] = mapped_column(SmallInteger)


class UsagerVelo(Base):
    __tablename__ = "usager_velo"
    id_usager: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    num_acc: Mapped[str] = mapped_column(ForeignKey("accident.num_acc"))
    grav: Mapped[int] = mapped_column(SmallInteger)
    sexe: Mapped[int | None] = mapped_column(SmallInteger)
    tranche_age: Mapped[str | None] = mapped_column(String(10))
    equipement_secu: Mapped[int | None] = mapped_column(SmallInteger)


class Utilisateur(Base):
    __tablename__ = "utilisateur"
    id_utilisateur: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    email: Mapped[str] = mapped_column(String(254), unique=True)
    mot_de_passe_hash: Mapped[str] = mapped_column(String(100))
    role: Mapped[str] = mapped_column(String(20), default="agent")
    collectivite: Mapped[str | None] = mapped_column(String(120))
    consentement_rgpd: Mapped[bool] = mapped_column(Boolean, default=False)
    date_creation: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    dernier_acces: Mapped[datetime | None] = mapped_column(DateTime)


class Prediction(Base):
    __tablename__ = "prediction"
    id_prediction: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    date_prediction: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    code_insee: Mapped[str | None] = mapped_column(ForeignKey("commune.code_insee"))
    id_utilisateur: Mapped[int | None] = mapped_column(ForeignKey("utilisateur.id_utilisateur"))
    variables: Mapped[str] = mapped_column(Text)
    proba_grave: Mapped[float] = mapped_column(Numeric(5, 4))
    score_risque: Mapped[int] = mapped_column(SmallInteger)
    version_modele: Mapped[str] = mapped_column(String(60))
    feedback_utile: Mapped[bool | None] = mapped_column(Boolean)
    feedback_commentaire: Mapped[str | None] = mapped_column(String(500))
