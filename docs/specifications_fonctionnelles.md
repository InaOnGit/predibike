# Spécifications fonctionnelles (C14)

## 1. Analyse du besoin

**Commanditaire** : service mobilités de la Région. **Problème** : les demandes de financement
d'aménagements cyclables des communes sont difficiles à comparer et à prioriser.
**Objectif** : fournir un indicateur de risque objectivé et des pistes d'aménagement pour chaque lieu étudié.
**Faisabilité** : données publiques disponibles (BAAC, météo, INSEE), modèle tabulaire atteignant
ROC-AUC ≈ 0,71 en test et 0,77 en validation croisée (XGBoost, 22 décembre 2026), temps de réponse de l'API mesuré à 24 ms en moyenne (42 ms au maximum) — suffisant pour un usage d'aide à la décision (et non de décision automatique).

## 2. Personas

| Persona | Besoin | Contraintes |
|---|---|---|
| **Claire, technicienne voirie (commune de 40 000 hab.)** | justifier une demande de piste cyclable | peu de temps, pas data scientist, usage au bureau |
| **Marc, chargé de mission mobilités (Région)** | comparer les demandes de plusieurs communes | besoin de chiffres comparables |
| **Sophie, élue adjointe aux mobilités** | comprendre le niveau de risque en réunion | malvoyante : utilise un zoom écran et le clavier |

## 3. User stories (backlog priorisé MoSCoW)

| ID | En tant que | je veux | afin de | Priorité | Critères d'acceptation |
|---|---|---|---|---|---|
| US1 | agent | me connecter de façon sécurisée | protéger l'accès à l'outil | Must | e-mail + mot de passe, message générique en cas d'erreur |
| US2 | technicienne | saisir un lieu et son contexte | obtenir un score de risque 0-100 | Must | résultat < 2 s, niveau écrit (faible / modéré / élevé) |
| US3 | technicienne | voir des recommandations classées | préparer ma demande de travaux | Must | au moins 1 recommandation, priorité et coût indicatif |
| US4 | chargé de mission | consulter l'accidentologie d'une commune | comparer les communes | Should | nb d'accidents, graves, pour 10 000 hab., évolution annuelle |
| US5 | agent | donner mon avis sur une estimation | améliorer le modèle | Should | avis oui/non + commentaire, enregistré en base |
| US6 | élue | utiliser l'outil au clavier avec un fort contraste | accéder à l'information | Must | RGAA : libellés, contraste ≥ 4.5:1, pas d'info par la couleur seule |
| US7 | développeur tiers | accéder aux données par API | réutiliser le jeu de données | Could | API REST documentée (OpenAPI), authentifiée |

## 4. Modélisation

### Cas d'utilisation

```mermaid
flowchart LR
    agent((Agent commune)) --> UC1[Se connecter]
    agent --> UC2[Estimer le risque d'un lieu]
    UC2 --> UC3[Consulter les recommandations]
    agent --> UC4[Donner un avis]
    charge((Chargé de mission)) --> UC5[Consulter le tableau de bord commune]
    admin((Administrateur)) --> UC6[Recharger le modèle]
    admin --> UC7[Superviser - Grafana]
```

### Séquence « Estimer le risque »

```mermaid
sequenceDiagram
    actor A as Agent
    participant S as Streamlit
    participant IA as API IA
    participant DB as PostgreSQL
    A->>S: saisit commune, date, heure, voirie
    S->>IA: POST /predict/lieu (JWT)
    IA->>DB: densité, aménagements, météo moyenne du mois
    IA->>IA: XGBoost -> probabilité -> score percentile -> recommandations
    IA->>DB: INSERT prediction (feedback loop)
    IA-->>S: score, niveau, recommandations
    S-->>A: affichage accessible
```

### Maquette (wireframe)

```
+--------------------------------------------------------------+
| PrediBike           | Estimer le risque d'accident vélo       |
| (o) Prédiction      | [Commune v] [Luminosité v] [Route v]    |
| ( ) Tableau de bord | [Date    ] [Météo     v] [Intersect. v] |
| ( ) À propos        | [Heure --o--] [Chaussée v] [Vitesse --o-]|
| [Se déconnecter]    | [ Calculer le score de risque ]          |
|                     | Score 72 | ÉLEVÉ (rouge + texte) | 54 % |
|                     | Recommandations : priorité, action, coût |
+--------------------------------------------------------------+
```

## 5. Exigences non fonctionnelles

- Accessibilité RGAA 4.1 / WCAG 2.1 AA (voir `accessibilite.md`).
- Sécurité : OWASP Top 10, données personnelles minimisées (voir `rgpd.md`).
- Performance : prédiction < 500 ms côté API (alerte si p95 > 1 s).
- Disponibilité : supervision Prometheus/Grafana, alerte si service indisponible > 30 s.
