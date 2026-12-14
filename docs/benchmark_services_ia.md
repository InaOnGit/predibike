# Benchmark des services d'IA (C7)

## Expression du besoin

- Classifier un contexte de circulation vélo (24 variables tabulaires) en « risque d'accident grave ».
- Données publiques françaises, utilisateurs : collectivités (hébergement UE souhaité).
- Budget réduit, équipe de 1-3 développeurs, explicabilité attendue par les élus.
- Fonctionnalités MLOps : suivi des expériences, versionnement, déploiement API, monitoring.

## Services comparés

| Critère (poids) | Azure ML AutoML | Google Vertex AI AutoML Tabular | AWS SageMaker Autopilot | Dataiku | **Open source : XGBoost / LightGBM + MLflow** |
|---|---|---|---|---|---|
| Performance tabulaire (25 %) | ★★★★ | ★★★★ | ★★★★ | ★★★★ | ★★★★ (mêmes algorithmes de boosting) |
| Coût (20 %) | calcul à l'usage (~1-3 €/h) | ~20 €/h d'entraînement | à l'usage | licence élevée | **gratuit** (Docker sur serveur existant) |
| Hébergement / RGPD (20 %) | région UE possible | région UE possible | région UE possible | on-premise possible | **auto-hébergé, maîtrise totale** |
| Explicabilité (10 %) | ★★★★ | ★★★ | ★★★ | ★★★★ | ★★★ (importance des variables, SHAP possible) |
| Dépendance fournisseur (10 %) | forte | forte | forte | forte | **aucune** |
| Intégration MLOps / CI (10 %) | ★★★★ | ★★★★ | ★★★★ | ★★★ | ★★★★ (GitHub Actions + registry) |
| Prise en main (5 %) | moyenne | moyenne | difficile | facile | moyenne |
| **Note pondérée /5** | 3,6 | 3,3 | 3,3 | 3,2 | **4,3** |

## Services de données externes

| Besoin | Options | Choix |
|---|---|---|
| Météo historique | Open-Meteo (gratuit, sans clé, historique ERA5), Météo-France API (clé, quotas), OpenWeatherMap (historique payant) | **Open-Meteo** |
| Référentiel communal | geo.api.gouv.fr (INSEE), fichiers INSEE bruts | **geo.api.gouv.fr** |

## Recommandation

Retenir une solution **open source auto-hébergée** : XGBoost et LightGBM (comparés à chaque
entraînement) avec **MLflow** pour le suivi et le registre des modèles. Les services cloud AutoML
offriraient des performances équivalentes sur ce volume (≈ 2 500 accidents), mais au prix d'un coût
récurrent et d'une dépendance fournisseur injustifiés pour des collectivités. Réévaluation prévue si
le périmètre s'étend à la France entière (Azure ML serait alors l'option la plus pertinente).
