# Coordination agile et MLOps (C16)

## Méthode : Scrum allégé (sprints d'une semaine) + tableau Kanban

| Rituel | Fréquence | Durée | Objectif |
|---|---|---|---|
| Sprint planning | lundi | 45 min | sélection des user stories, estimation en points |
| Daily meeting | chaque jour | 10 min | fait / à faire / blocages |
| Revue de sprint | vendredi | 30 min | démo de l'incrément au commanditaire (Région) |
| Rétrospective | vendredi | 20 min | format « Start / Stop / Continue » |
| Point veille | vendredi | 15 min | partage des fiches de veille (voir `veille.md`) |

**Outils** : GitHub Projects (tableau Kanban *Backlog → À faire → En cours → Revue → Terminé*),
issues (modèles *user story* et *incident*), pull requests avec revue obligatoire,
commits conventionnels (`feat:`, `fix:`…) exploités par semantic-release.

## Rôles

| Rôle | Responsabilités |
|---|---|
| Product Owner (chargé de mission Région) | priorise le backlog, valide les démos |
| Développeur IA (moi) | Scrum Master, développement, MLOps |
| Data scientist (binôme) | revue du protocole d'évaluation |
| Référent accessibilité (DSI région) | recette RGAA |

## Workflow Git

`main` (production, protégée) ← `develop` ← `feature/<us>` ; chaque PR déclenche la CI
(lint + tests) ; fusion sur `main` → semantic-release crée la version → CD publie les images.

## Cycle MLOps

```mermaid
flowchart LR
    D[Données<br/>etl] --> V[Validation<br/>des données] --> T[Entraînement<br/>XGBoost / LightGBM]
    T --> E[Évaluation +<br/>seuils qualité] --> R[Registry MLflow<br/>alias champion]
    R --> S[Service API IA] --> M[Monitoring<br/>dérive, latence]
    M -->|alerte PSI > 0.2| D
    S --> F[Feedback<br/>utilisateurs] --> D
```

## Planning (sprints)

| Sprint | Objectif | Livrables |
|---|---|---|
| 1 | Cadrage | specs, architecture, MCD/MLD/MPD, veille |
| 2 | Données | ETL 4 sources + big data, base PostGIS, API données |
| 3 | Modèle | benchmark, entraînement, MLflow, tests modèle |
| 4 | Application | API IA, Streamlit, accessibilité |
| 5 | Industrialisation | Docker, CI/CD, monitoring, alertes |
| 6 | Recette | corrections d'incidents, documentation, v1.0.0 |
