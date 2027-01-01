# Modèle Conceptuel des Données — Merise (C4)

Le MCD montre uniquement les **entités**, les **associations** (relations) et leurs **cardinalités** `(min,max)`.
Le détail des colonnes est dans le script SQL ([`mpd.md`](mpd.md)).

![MCD PrediBike](img/mcd.png)

Lecture d'une cardinalité: la cardinalité écrite près d'une entité dit combien de fois cette entité
participe à l'association. Exemple: `COMMUNE (0,n) — localiser — (1,1) ACCIDENT` signifie qu'une commune
localise zéro ou plusieurs accidents, et qu'un accident est localisé dans une et une seule commune.

## Associations et cardinalités

| Association | Entité | Cardinalité | Entité | Cardinalité |
|---|---|---|---|---|
| regrouper | DEPARTEMENT | (1,n) | COMMUNE | (1,1) |
| relever | DEPARTEMENT | (0,n) | METEO_JOURNALIERE | (1,1) |
| situer | DEPARTEMENT | (0,n) | ACCIDENT | (1,1) |
| localiser | COMMUNE | (0,n) | ACCIDENT | (1,1) |
| impliquer | ACCIDENT | (1,n) | USAGER_VELO | (1,1) |
| équiper | COMMUNE | (0,n) | AMENAGEMENT_CYCLABLE | (1,1) |
| concerner | COMMUNE | (0,n) | PREDICTION | (0,1) |
| demander | UTILISATEUR | (0,n) | PREDICTION | (0,1) |

## Règles de gestion

1. Une commune appartient à un et un seul département; un département regroupe plusieurs communes.
2. Un accident est localisé dans une seule commune (et donc dans un seul département); une commune peut n'avoir aucun accident.
   L'association « situer » est redondante avec « localiser » et « regrouper »: elle correspond à la colonne `code_dep` de la table `accident`, conservée pour filtrer plus vite.
3. Un accident de vélo implique au moins un usager cycliste (règle métier; la base n'impose pas ce minimum).
4. La météo est relevée une fois par jour et par département (station du chef-lieu).
5. Un aménagement cyclable appartient à une commune; il y a un relevé par commune, par type et par année de mesure (BNAC).
6. Une prédiction est demandée par un utilisateur authentifié et concerne une commune. Les deux liens sont facultatifs (0,1):
   à la suppression de l'utilisateur (RGPD), la prédiction est conservée mais détachée (`ON DELETE SET NULL`).

## Dictionnaire de données (extrait)

| Donnée | Type | Source | Personnelle ? |
|---|---|---|---|
| num_acc | texte(20) | BAAC | non (identifiant technique) |
| grav | entier 1-4 | BAAC | indirecte → conservée sans identifiant |
| an_nais | entier | BAAC | **oui** → transformée en `tranche_age`, non stockée |
| adr | texte | BAAC | **oui** (adresse) → non stockée |
| email | texte | application | **oui** → finalité gestion des accès, purge 3 ans |
