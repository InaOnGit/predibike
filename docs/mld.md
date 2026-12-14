# Modèle Logique des Données (C4)

Clé primaire **soulignée** (notée `PK`), clé étrangère précédée de `#`.

```
DEPARTEMENT (PK code_dep, nom, latitude_station, longitude_station)
COMMUNE (PK code_insee, nom, #code_dep, population, superficie_km2, densite_hab_km2, latitude, longitude)
METEO_JOURNALIERE (PK id_meteo, #code_dep, date, temperature_moy, precipitations_mm, vent_max_kmh)
        UNIQUE (code_dep, date)
AMENAGEMENT_CYCLABLE (PK id_amenagement, #code_insee, type_amenagement, voie, longueur_km, zone_30,
        date_mise_service, source_url, date_collecte)
ACCIDENT (PK num_acc, date_accident, heure, #code_insee, #code_dep, lum, agg, int, atm, col, catr, circ,
        nbv, vosp, prof, plan, surf, infra, situ, vma, latitude, longitude, grave)
USAGER_VELO (PK id_usager, #num_acc, grav, sexe, tranche_age, equipement_secu)
UTILISATEUR (PK id_utilisateur, email, mot_de_passe_hash, role, collectivite, consentement_rgpd,
        date_creation, dernier_acces)   UNIQUE (email)
PREDICTION (PK id_prediction, date_prediction, #code_insee, #id_utilisateur, variables, proba_grave,
        score_risque, version_modele, feedback_utile, feedback_commentaire)
```

Passage MCD → MLD : chaque association 1,n devient une clé étrangère côté « n » ;
aucune association n,n (pas de table de jointure nécessaire).
