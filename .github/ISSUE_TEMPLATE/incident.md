---
name: Incident technique
about: Signaler et documenter un incident en production (C21)
title: "[INCIDENT] "
labels: incident
---

## Description
<!-- Que se passe-t-il ? Quel service (api-ia, api-data, app, etl, mlflow, db) ? -->

## Détection
- [ ] Alerte Prometheus / Grafana (nom de l'alerte : ...)
- [ ] Retour utilisateur
- [ ] Échec de pipeline CI/CD

## Impact
<!-- Utilisateurs concernés, fonctionnalités indisponibles, gravité (critique / majeure / mineure) -->

## Reproduction
1.
2.

## Journaux / messages d'erreur
```text
(extrait de `docker compose logs <service>` ou logs/<service>.log)
```

## Analyse de la cause racine

## Correctif apporté
<!-- Lien vers la PR, tests ajoutés pour éviter la régression -->

## Documentation
- [ ] Ajouté à docs/incidents.md
