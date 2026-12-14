# Accessibilité (C10, C14, C17)

Référentiel : **RGAA 4.1** (WCAG 2.1 niveau AA). Déclaration : conformité partielle (audit interne).

| Critère | Mise en œuvre dans PrediBike |
|---|---|
| 1. Images / icônes | aucune information portée par une image seule ; emoji doublés d'un texte (« 🔴 ÉLEVÉ ») |
| 3. Couleurs | niveau de risque écrit en toutes lettres ; contraste texte #1A1A1A / fond #FFFFFF = 17:1 ; bouton #0B5D1E = 7,6:1 |
| 4. Multimédia / graphiques | chaque graphique a une alternative textuelle (tableau « Données du graphique ») |
| 8. Langue | interface entièrement en français |
| 11. Formulaires | chaque champ a un libellé visible et une aide (`help`) ; libellés explicites (« Vitesse maximale autorisée (km/h) ») ; autocomplétion e-mail / mot de passe |
| 12. Navigation | navigation clavier native (Tab / Entrée), menu latéral, bouton de déconnexion |
| 13. Consultation | pas de limite de temps sur les formulaires ; messages d'erreur explicites et non techniques |

Protocole de test : navigation au clavier seul, zoom 200 %, extension WAVE, Lighthouse (score accessibilité).
Limites connues : composants Streamlit tiers (carte) partiellement accessibles → alternative tabulaire fournie.
