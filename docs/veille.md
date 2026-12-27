# Veille technique et réglementaire (C6)

Projet mené seul, à temps partiel (le soir et les jours de cours, depuis septembre 2026). La veille est donc
**légère, informelle et proportionnée**. Ce document décrit ce qui a été réellement fait, sans prétendre à un
dispositif plus formalisé.

## Organisation

| Élément | Choix réel |
|---|---|
| Veille technique | suivi de professionnels du métier sur LinkedIn (et, plus ponctuellement, d'autres réseaux sociaux) |
| Partage de connaissances | dans mon entreprise, j'ai organisé des séances où les développeurs partagent leurs savoir-faire sur des sujets communs |
| Rôle de la veille | source d'inspiration : repérer des sujets à approfondir, puis chercher dans les sources de référence |
| Veille réglementaire | vérification des sites de référence au moment de la mise en place de chaque outil ou traitement (voir ci-dessous) |
| Outillage | aucun outil dédié (ni agrégateur RSS, ni gestionnaire de références) |
| Automatisation | envisagée avec n8n (flux automatisé de collecte), non retenue : les moyens disponibles suffisaient pour un projet individuel |

## Sites de référence consultés lors des mises en place

| Thème | Sites de référence |
|---|---|
| MLOps | documentation et notes de version de MLflow, XGBoost, LightGBM |
| Réglementation données | CNIL, data.gouv.fr (licences des jeux de données) |
| Métier | CEREMA |

## Points de vigilance pris en compte dans le projet

Ces décisions ont été prises à la mise en place des outils, en vérifiant la source de référence. Elles ne sont pas issues d'un cycle de veille périodique avec fiches datées.

| Sujet | Constat | Décision dans le projet |
|---|---|---|
| Réglementation de l'IA | un outil d'aide à la décision doit rester transparent et sous supervision humaine | mention « aide à la décision » dans l'application et le README |
| Données publiques (CNIL) | minimisation, pas de ré-identification | suppression de l'adresse, âge en tranche |
| MLflow 3 | les alias du registre remplacent les « stages » | alias `champion` |
| Algorithmes | XGBoost et LightGBM sont proches sur de petits jeux tabulaires | comparaison systématique, retenue du meilleur ROC-AUC de test |
| OWASP API | authentification, limitation des ressources | JWT obligatoire, pagination bornée, validation Pydantic |
| RGAA 4.1 | information non portée par la couleur seule | niveau de risque écrit, alternative tabulaire aux graphiques |
| BAAC | format modifié en 2022 (voir INC-001) | normalisation des colonnes dans `extract_baac.py` |

## Limites assumées

- Aucun journal de veille daté : la veille est décrite, mais non tracée.
- Pas de veille réglementaire périodique : elle est faite à la mise en place des outils et des traitements.
- Aucun exemple documenté où un contenu de veille a, seul, modifié une décision : elle a surtout servi à orienter les recherches.
