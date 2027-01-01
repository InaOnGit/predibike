# Conformité RGPD (C4, C17, C20)

## Registre des traitements

| Traitement | Finalité | Données | Base légale | Durée | Mesures |
|---|---|---|---|---|---|
| Accidentologie BAAC | Analyse statistique du risque vélo | caractéristiques d'accident, gravité, sexe, **tranche d'âge** | mission d'intérêt public (licence ouverte) | durée du projet | suppression de l'adresse et de l'année de naissance, pas d'identifiant d'usager |
| Aménagements cyclables (BNAC) | Variables explicatives du risque par commune | kilomètres d'aménagements par commune et par type (aucune donnée personnelle) | mission d'intérêt public, licence ouverte | durée du projet | attribution « BNAC / contributeurs OpenStreetMap, via data.gouv.fr » |
| Comptes utilisateurs | Gestion des accès à l'outil | e-mail professionnel, collectivité, rôle, hash du mot de passe | intérêt légitime | 3 ans après la dernière connexion | bcrypt, procédure `purge_rgpd()`, accès admin restreint |
| Historique des prédictions | Feedback loop / amélioration du modèle | variables du lieu, score, avis | intérêt légitime | rattachement à l'utilisateur supprimé après 2 ans | anonymisation, aucune donnée libre obligatoire |
| Journaux techniques | Supervision et détection d'incidents | horodatage, route, statut, durée | intérêt légitime | rotation 3 × 5 Mo | e-mails masqués automatiquement (`j***@lyon.fr`) |

## Principes appliqués

- **Minimisation** : seules les variables utiles au modèle sont stockées (`clean_aggregate.py`).
- **Pseudonymisation** : âge → tranche d'âge ; aucune adresse ; logs filtrés (`logging_config.py`).
- **Sécurité** : JWT à durée limitée (60 min), mots de passe hachés, utilisateur non-root, secrets hors du code.
- **Droits des personnes** : suppression de compte par l'administrateur (`DELETE FROM utilisateur WHERE email = ...`),
  les prédictions passent automatiquement en `id_utilisateur = NULL` (`ON DELETE SET NULL`).
- **Information** : mention sur l'écran de connexion (finalité, durée, contact DPO).

## Purge

```sql
CALL purge_rgpd();   -- planifiable via pg_cron ou une tâche planifiée, à lancer manuellement car non planifié par défaut
```
