# Veille technique et réglementaire (C6)

## Organisation

| Élément | Choix |
|---|---|
| Thématiques | (1) MLOps & modèles tabulaires, (2) réglementation IA & données, (3) accessibilité, (4) sécurité routière vélo |
| Fréquence | 2 h / semaine, créneau fixe le vendredi matin ; synthèse partagée en rituel d'équipe (15 min) |
| Outils | Feedly (agrégation RSS), Zotero (archivage), GitHub Discussions « Veille » (partage), alertes Google Scholar |
| Méthode | collecte → tri (pertinence / fiabilité de la source) → fiche de synthèse → recommandation → décision tracée dans `journal.md` |
| Travail collectif | chaque membre suit une thématique et présente ses fiches ; vote des recommandations à appliquer |

## Sources sélectionnées (critère : source primaire ou reconnue)

| Thème | Sources |
|---|---|
| MLOps | blog et release notes MLflow, documentation XGBoost / LightGBM, papers with code, Made With ML |
| Réglementation | CNIL (fiches IA), EUR-Lex (AI Act — règlement UE 2024/1689), Legifrance |
| Accessibilité | DINUM / RGAA 4.1, W3C WAI (WCAG 2.2) |
| Sécurité | OWASP Top 10 et API Security Top 10, CERT-FR |
| Métier | ONISR (bilans annuels), CEREMA (guides aménagements cyclables), Club des villes et territoires cyclables |

## Fiches de synthèse et recommandations

| Date | Sujet | Synthèse | Recommandation appliquée |
|---|---|---|---|
| S1 | AI Act | Un outil d'aide à la décision pour collectivités n'est pas un système « à haut risque » de l'annexe III, mais impose transparence et supervision humaine | Mention « aide à la décision, ne remplace pas l'arbitrage » dans l'appli et le README |
| S2 | CNIL — IA et données publiques | Réutilisation de données publiques possible si minimisation et absence de ré-identification | Suppression adresse / année de naissance (tranche d'âge) |
| S3 | MLflow 3 | Nouveau paramètre `name=` pour `log_model`, aliases du registry remplaçant les « stages » | Utilisation de l'alias `champion` |
| S4 | XGBoost vs LightGBM | Performances proches sur petits jeux tabulaires, LightGBM plus rapide à grande échelle | Comparer les deux à chaque entraînement et retenir le meilleur ROC-AUC |
| S5 | OWASP API Top 10 | Risques : authentification cassée, absence de limitation des ressources | JWT obligatoire, pagination bornée (`limit ≤ 1000`), validation Pydantic |
| S6 | RGAA 4.1 | Information non portée par la seule couleur, alternatives textuelles des graphiques | Niveau de risque écrit + icône, tableau de données sous chaque graphique |
| S7 | BAAC | Format homogène depuis 2019 ; renommage `Accident_Id` en 2022 | Normalisation des noms de colonnes dans `extract_baac.py` |
