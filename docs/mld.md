# Modèle Logique des Données (C4)

Le MLD est le MCD traduit en tables. On ne garde que les **clés primaires** (PK, soulignées) et les
**clés étrangères** (FK, précédées de `#`). Les autres colonnes sont décrites dans le script SQL.

![MLD PrediBike](img/mld.png)

## Notation textuelle

```
DEPARTEMENT (code_dep)
COMMUNE (code_insee, #code_dep)
METEO_JOURNALIERE (id_meteo, #code_dep)
AMENAGEMENT_CYCLABLE (id_amenagement, #code_insee)
ACCIDENT (num_acc, #code_insee, #code_dep)
USAGER_VELO (id_usager, #num_acc)
UTILISATEUR (id_utilisateur)
PREDICTION (id_prediction, #code_insee, #id_utilisateur)
```

## Passage du MCD au MLD

- Chaque entité devient une table, avec son identifiant comme clé primaire.
- Chaque association de cardinalité maximale 1 d'un côté et n de l'autre devient une **clé étrangère placée côté « 1,1 » ou « 0,1 »** (côté de la table « enfant »).
- Il n'y a aucune association n,n: aucune table de jointure n'est nécessaire.
