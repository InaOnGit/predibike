"""Recommandations d'aménagement cyclable à partir du contexte du lieu et du score de risque.

Règles métier issues du guide CEREMA "Aménagements cyclables" (vitesse / séparation des flux).
Coût indicatif : € (< 50 k€), €€ (50-300 k€), €€€ (> 300 k€).
"""
from __future__ import annotations


def recommend(features: dict, score: int) -> list[dict]:
    vma = features.get("vma") or 50
    vosp = features.get("vosp") or 0
    agg = features.get("agg") or 2
    reco: list[dict] = []

    def add(titre, detail, cout, priorite):
        reco.append({"titre": titre, "detail": detail, "cout": cout, "priorite": priorite})

    if agg == 2 and vma >= 50:
        add("Passer la voie en zone 30", "Réduire la vitesse autorisée à 30 km/h (signalisation + ralentisseurs).", "€", 1)
    if vosp == 0 and vma >= 50:
        add("Créer une piste cyclable séparée", "Au-delà de 50 km/h, le CEREMA préconise la séparation physique des flux.", "€€€", 1)
    elif vosp == 0:
        add("Marquer une bande ou un double-sens cyclable", "Aménagement léger adapté aux voies apaisées.", "€", 2)
    if agg == 1 and vma >= 70:
        add("Aménager une voie verte hors agglomération", "Itinéraire bidirectionnel séparé de la chaussée.", "€€€", 1)
    if (features.get("lum") or 1) in (3, 4, 5) or not 7 <= (features.get("heure") or 12) <= 19:
        add("Renforcer l'éclairage public", "Éclairage LED des carrefours et traversées cyclables.", "€€", 2)
    if (features.get("int") or 1) in (2, 3, 4, 5, 6, 7, 9):
        add("Sécuriser l'intersection", "Sas vélo, plateau surélevé, réduction des rayons de giration.", "€€", 1)
    if (features.get("surf") or 1) != 1:
        add("Améliorer le revêtement et le drainage", "Limiter les glissances par temps de pluie.", "€€", 3)
    if (features.get("km_amenagements_10k_hab") or 0) < 1:
        add("Planifier un schéma directeur vélo", "Réseau cyclable communal peu dense : prioriser les liaisons structurantes.", "€", 2)
    if not reco:
        add("Maintenir et surveiller", "Pas d'aménagement prioritaire identifié ; suivre l'accidentologie annuelle.", "€", 3)

    if score >= 70:
        for r in reco:
            r["priorite"] = max(1, r["priorite"] - 1)
    return sorted(reco, key=lambda r: r["priorite"])
