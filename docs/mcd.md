# Modèle Conceptuel des Données — Merise (C4)

```mermaid
erDiagram
    DEPARTEMENT ||--|{ COMMUNE : "regroupe (1,n)"
    DEPARTEMENT ||--o{ METEO_JOURNALIERE : "mesure (0,n)"
    COMMUNE ||--o{ ACCIDENT : "localise (0,n)"
    COMMUNE ||--o{ AMENAGEMENT_CYCLABLE : "équipe (0,n)"
    ACCIDENT ||--|{ USAGER_VELO : "implique (1,n)"
    UTILISATEUR ||--o{ PREDICTION : "demande (0,n)"
    COMMUNE ||--o{ PREDICTION : "concerne (0,n)"

    DEPARTEMENT { string code_dep PK
                  string nom }
    COMMUNE { string code_insee PK
              string nom
              int population
              decimal superficie_km2 }
    METEO_JOURNALIERE { date date
                        decimal temperature_moy
                        decimal precipitations_mm
                        decimal vent_max_kmh }
    ACCIDENT { string num_acc PK
               date date_accident
               int heure
               int vma
               bool grave }
    USAGER_VELO { int grav
                  string tranche_age }
    AMENAGEMENT_CYCLABLE { string type_amenagement
                           decimal longueur_km
                           bool zone_30 }
    UTILISATEUR { string email
                  string role }
    PREDICTION { datetime date_prediction
                 decimal proba_grave
                 int score_risque
                 bool feedback_utile }
```

## Règles de gestion

1. Une commune appartient à un et un seul département ; un département regroupe plusieurs communes.
2. Un accident est localisé dans une seule commune ; une commune peut n'avoir aucun accident.
3. Un accident vélo implique au moins un usager cycliste.
4. La météo est relevée une fois par jour et par département (station du chef-lieu).
5. Un aménagement cyclable appartient à une commune (issu du site municipal).
6. Une prédiction est demandée par un utilisateur authentifié et concerne une commune ;
   à la suppression de l'utilisateur (RGPD), la prédiction est conservée mais anonymisée.

## Dictionnaire de données (extrait)

| Donnée | Type | Source | Personnelle ? |
|---|---|---|---|
| num_acc | texte(20) | BAAC | non (identifiant technique) |
| grav | entier 1-4 | BAAC | indirecte → conservée sans identifiant |
| an_nais | entier | BAAC | **oui** → transformée en `tranche_age`, non stockée |
| adr | texte | BAAC | **oui** (adresse) → non stockée |
| email | texte | application | **oui** → finalité gestion des accès, purge 3 ans |
