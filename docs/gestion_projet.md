# Coordination et MLOps (C16)

## Contexte réel

Projet mené **seule**, à temps partiel : le soir et les jours de cours, depuis septembre 2026. Il n'y a
ni équipe, ni sprints, ni rituels d'équipe. L'organisation est volontairement légère et repose sur
l'**outillage GitHub**, qui apporte la rigueur qu'une équipe apporterait.

## Méthode

Petites évolutions successives, livrées souvent. Chaque changement :

1. a sa **branche** ;
2. passe par une **pull request** avec un modèle à remplir (type de changement, tests, absence de secret) ;
3. est vérifié automatiquement par la **CI** (lint, tests, démarrage de la stack) ;
4. est fusionné par *squash* sur `main`, ce qui déclenche la version, puis la livraison.

**Outils** : issues (modèles *user story* et *incident*), pull requests (modèle dans `.github/`),
commits conventionnels (`feat:`, `fix:`, `docs:`…) exploités par semantic-release, GitHub Actions.

## Workflow Git

`main` (branche unique de référence, non protégée) ← `feature/...` ou `fix/...` ; chaque pull request
déclenche la CI ; la fusion sur `main` fait créer la version par semantic-release, puis le CD publie
l'image. Pas de branche `develop`.

## Cycle MLOps

```mermaid
flowchart LR
    D[Données<br/>etl] --> V[Validation<br/>des données] --> T[Entraînement<br/>XGBoost / LightGBM]
    T --> E[Évaluation +<br/>seuils qualité] --> R[Registry MLflow<br/>alias champion]
    R --> S[Service API IA] --> M[Monitoring<br/>dérive, latence]
    M -->|alerte PSI > 0.2| D
    S --> F[Feedback<br/>utilisateurs] --> D
```

## Étapes du projet

Les étapes ci-dessous décrivent l'ordre de réalisation, non un découpage en sprints.

| Étape | Objectif | Livrables |
|---|---|---|
| 1 | Cadrage | spécifications, architecture, MCD/MLD/MPD |
| 2 | Données | ETL des sources, base PostGIS, API de données |
| 3 | Modèle | benchmark, entraînement, MLflow, tests du modèle |
| 4 | Application | API IA, Streamlit, accessibilité |
| 5 | Industrialisation | Docker, CI/CD, supervision, alertes |
| 6 | Recette | corrections d'incidents, documentation, versions 1.0.0 à 1.0.3 |
