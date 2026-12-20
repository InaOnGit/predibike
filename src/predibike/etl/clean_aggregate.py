"""C3 - Règles d'agrégation et de nettoyage des données multi-sources.

Sources : BAAC (fichiers), Open-Meteo (API REST), BNAC (fichier, aménagements cyclables), INSEE (base SQL).
Règles appliquées :
  - suppression des entrées corrompues (clé manquante, coordonnées hors zone, valeurs impossibles),
  - homogénéisation des formats (codes INSEE sur 5 caractères, décimales, dates, unités km/m, booléens),
  - codes BAAC "-1 / non renseigné" convertis en valeurs manquantes,
  - minimisation RGPD : année de naissance -> tranche d'âge, aucune adresse conservée,
  - jointures : accident x commune x météo du jour x aménagements de la commune.
"""
from __future__ import annotations

import re
from datetime import date

import numpy as np
import pandas as pd

from predibike import config
from predibike.logging_config import get_logger
from predibike.ml.features import RANGES

log = get_logger("predibike.etl")

LAT_RANGE, LON_RANGE = (44.0, 46.6), (3.6, 7.3)  # emprise Rhône-Alpes
LYON_ARRONDISSEMENTS = {f"6938{i}": "69123" for i in range(1, 10)}


def _num(series: pd.Series) -> pd.Series:
    """'45,7640' -> 45.764 ; ' -1' -> NaN"""
    out = pd.to_numeric(series.astype(str).str.strip().str.replace(",", ".", regex=False), errors="coerce")
    return out.where(out != -1)


def normalize_code_insee(series: pd.Series) -> pd.Series:
    s = series.astype(str).str.strip().str.replace(".0", "", regex=False).str.zfill(5)
    return s.replace(LYON_ARRONDISSEMENTS)


# --------------------------------------------------------------------------- communes
def clean_communes(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out["code_insee"] = normalize_code_insee(out["code_insee"])
    out["code_dep"] = out["code_dep"].astype(str).str.zfill(2)
    out = out.dropna(subset=["code_insee", "nom", "population"])
    out = out[out["population"] > 0].drop_duplicates("code_insee")
    if "densite_hab_km2" not in out:
        out["densite_hab_km2"] = (out["population"] / out["superficie_km2"]).round(1)
    return out[["code_insee", "nom", "code_dep", "population", "superficie_km2", "densite_hab_km2", "latitude", "longitude"]]


# --------------------------------------------------------------------------- aménagements
def _longueur_km(value: str) -> float | None:
    if not isinstance(value, str):
        return None
    m = re.match(r"^\s*([\d\s]+(?:[.,]\d+)?)\s*(km|m)\s*$", value.lower())
    if not m:
        return None
    number = float(m.group(1).replace(" ", "").replace(",", "."))
    return round(number / 1000, 3) if m.group(2) == "m" else number


def _bool_fr(value) -> bool:
    return str(value).strip().lower() in {"oui", "x", "yes", "true", "1"}


def clean_amenagements(df: pd.DataFrame, communes: pd.DataFrame) -> pd.DataFrame:
    """BNAC : une ligne par commune, année de mesure et type d'aménagement avec des km déclarés (> 0)."""
    cols = ["code_insee", "type_amenagement", "annee_mesure", "longueur_km", "source_url", "date_collecte"]
    if df.empty:
        return pd.DataFrame(columns=cols)
    out = pd.DataFrame({
        "code_insee": df["geocode_commune"].astype(str).str.strip().str.zfill(5),
        "type_amenagement": df["type_amenagement"].astype(str).str.strip().str.lower(),
        "annee_mesure": pd.to_numeric(df["annee"], errors="coerce"),
        "longueur_km": pd.to_numeric(df["numerateur"], errors="coerce").round(3),
    })
    before = len(out)
    out = out.dropna(subset=["annee_mesure", "longueur_km"])
    out = out[out["longueur_km"] > 0]  # on ne stocke que les aménagements déclarés (0 km = absence de ligne)
    out = out[out["code_insee"].isin(set(communes["code_insee"]))]
    out["annee_mesure"] = out["annee_mesure"].astype(int)
    out = out.drop_duplicates(["code_insee", "type_amenagement", "annee_mesure"])
    out["source_url"] = config.AMENAGEMENTS_URL
    out["date_collecte"] = date.today()
    log.info(f"Aménagements : {before - len(out)} lignes écartées (0 km, hors périmètre ou invalides), {len(out)} conservées")
    return out[cols].reset_index(drop=True)


def aggregate_amenagements(am: pd.DataFrame) -> pd.DataFrame:
    """Indicateurs par commune ET par année de mesure : km, nombre de types, part d'aménagements sécurisés."""
    cols = ["code_insee", "annee_mesure", "km_amenagements", "nb_types_amenagements", "part_securise"]
    if am.empty:
        return pd.DataFrame(columns=cols)
    am = am.assign(km_securise=am["longueur_km"].where(am["type_amenagement"].isin(config.TYPES_SECURISES), 0.0))
    g = am.groupby(["code_insee", "annee_mesure"])
    out = pd.DataFrame({
        "km_amenagements": g["longueur_km"].sum(),
        "nb_types_amenagements": g["type_amenagement"].nunique(),
        "km_securise": g["km_securise"].sum(),
    }).reset_index()
    out["part_securise"] = (out["km_securise"] / out["km_amenagements"]).round(3)
    out["km_amenagements"] = out["km_amenagements"].round(2)
    return out[cols]


# --------------------------------------------------------------------------- météo
def clean_meteo(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out["code_dep"] = out["code_dep"].astype(str).str.zfill(2)
    out["date"] = pd.to_datetime(out["date"]).dt.date
    for col in ("temperature_moy", "precipitations_mm", "vent_max_kmh"):
        out[col] = pd.to_numeric(out[col], errors="coerce")
    out = out.dropna(subset=["temperature_moy"])
    out = out[out["temperature_moy"].between(-30, 45)]
    out["precipitations_mm"] = out["precipitations_mm"].fillna(0).clip(0, 300)
    out["vent_max_kmh"] = out["vent_max_kmh"].clip(0, 200)
    return out.drop_duplicates(["code_dep", "date"]).reset_index(drop=True)


# --------------------------------------------------------------------------- accidents
def clean_accidents(baac: dict[str, pd.DataFrame], communes: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    c = baac["caracteristiques"].copy()
    lieux = baac["lieux"].drop_duplicates("Num_Acc")  # 1 accident peut avoir plusieurs lieux : on garde le 1er
    df = c.merge(lieux, on="Num_Acc", how="left", suffixes=("", "_lieu"))

    out = pd.DataFrame({"num_acc": df["Num_Acc"].astype(str).str.strip()})
    out["code_insee"] = normalize_code_insee(df["com"])
    out["code_dep"] = df["dep"].astype(str).str.zfill(2)
    hrmn = df["hrmn"].astype(str).str.replace(":", "", regex=False).str.zfill(4)
    out["heure"] = pd.to_numeric(hrmn.str[:2], errors="coerce")
    out["date_accident"] = pd.to_datetime(
        dict(year=_num(df["an"]), month=_num(df["mois"]), day=_num(df["jour"])), errors="coerce"
    ).dt.date
    for col in ("lum", "agg", "int", "atm", "col", "catr", "circ", "nbv", "vosp", "prof", "plan", "surf", "infra", "situ", "vma"):
        out[col] = _num(df[col]) if col in df else np.nan
    out["latitude"], out["longitude"] = _num(df["lat"]), _num(df["long"])

    before = len(out)
    out = out.dropna(subset=["num_acc", "date_accident", "heure"])
    out = out[out["code_insee"].isin(set(communes["code_insee"]))]
    bad_geo = ~(out["latitude"].between(*LAT_RANGE) & out["longitude"].between(*LON_RANGE))
    out.loc[bad_geo, ["latitude", "longitude"]] = np.nan
    out.loc[~out["vma"].between(5, 130), "vma"] = np.nan
    out.loc[out["atm"] == 9, "atm"] = np.nan  # 9 = "autre" non exploitable
    for col, (lo, hi) in RANGES.items():  # codes hors nomenclature BAAC -> valeur manquante
        if col in out and col not in ("vma",):
            out.loc[~out[col].between(lo, hi) & out[col].notna(), col] = np.nan
    out = out.drop_duplicates("num_acc")
    log.info(f"Accidents : {before - len(out)} entrées corrompues supprimées, {bad_geo.sum()} coordonnées invalidées")

    usagers = clean_usagers_velo(baac, out)
    grave = usagers.groupby("num_acc")["grav"].apply(lambda g: int(g.isin([2, 3]).any()))
    out["grave"] = out["num_acc"].map(grave)
    out = out.dropna(subset=["grave"])
    out["grave"] = out["grave"].astype(int)
    return out.reset_index(drop=True), usagers[usagers["num_acc"].isin(out["num_acc"])]


def clean_usagers_velo(baac: dict[str, pd.DataFrame], accidents: pd.DataFrame) -> pd.DataFrame:
    """Usagers cyclistes uniquement, pseudonymisés (pas d'année de naissance exacte)."""
    v, u = baac["vehicules"], baac["usagers"]
    velos = v[v["catv"].astype(str).str.strip().isin(config.CATV_VELO)][["Num_Acc", "id_vehicule"]]
    cyc = u.merge(velos, on=["Num_Acc", "id_vehicule"], how="inner")
    cyc = cyc[cyc["Num_Acc"].isin(set(accidents["num_acc"]))]
    annee = cyc["Num_Acc"].map(accidents.set_index("num_acc")["date_accident"].map(lambda d: d.year))
    age = annee - _num(cyc["an_nais"])
    out = pd.DataFrame({
        "num_acc": cyc["Num_Acc"].astype(str),
        "grav": _num(cyc["grav"]),
        "sexe": _num(cyc["sexe"]),
        "tranche_age": pd.cut(age, [0, 17, 29, 44, 64, 120], labels=["0-17", "18-29", "30-44", "45-64", "65+"]).astype(str),
        "equipement_secu": _num(cyc.get("secu1", pd.Series(np.nan, index=cyc.index))),
    })
    out = out.dropna(subset=["grav"])
    out["tranche_age"] = out["tranche_age"].replace("nan", "inconnu")
    return out.reset_index(drop=True)


# --------------------------------------------------------------------------- jeu final
def annee_mesure_retenue(annees_accident: pd.Series, annees_disponibles: list[int]) -> pd.Series:
    """Année de mesure des aménagements utilisée pour chaque accident (option C).

    Un accident est rapproché de la mesure de SA année, bornée à la série disponible. Les accidents
    antérieurs à la première mesure (2020-2021 pour une série débutant en 2022) utilisent cette
    première mesure : hypothèse de réseau stable, à citer comme limite. Les mesures postérieures
    à la dernière année d'accident ne servent jamais à l'entraînement.
    """
    dispo = sorted(annees_disponibles)
    bas = dispo[0]
    haut = max([a for a in dispo if a <= annees_accident.max()] or [bas])
    return annees_accident.clip(bas, haut)


def build_ml_dataset(acc: pd.DataFrame, communes: pd.DataFrame, meteo: pd.DataFrame, am_agg: pd.DataFrame) -> pd.DataFrame:
    df = acc.merge(meteo, left_on=["code_dep", "date_accident"], right_on=["code_dep", "date"], how="left")
    df = df.merge(communes[["code_insee", "population", "densite_hab_km2"]], on="code_insee", how="left")
    dates = pd.to_datetime(df["date_accident"])
    fill = ["km_amenagements", "nb_types_amenagements", "part_securise"]
    if am_agg.empty:
        df[fill] = 0.0
    else:
        df["annee_mesure"] = annee_mesure_retenue(dates.dt.year, am_agg["annee_mesure"].unique().tolist())
        df = df.merge(am_agg, on=["code_insee", "annee_mesure"], how="left")
        df[fill] = df[fill].fillna(0)  # commune sans aucun aménagement déclaré cette année-là
    df["mois"] = dates.dt.month
    df["jour_semaine"] = dates.dt.dayofweek
    df["km_amenagements_10k_hab"] = (df["km_amenagements"] / (df["population"] / 10_000)).round(3)
    return df.drop(columns=["date"])
