"""C10 / C17 - Application PrediBike (Streamlit) destinée aux agents des collectivités.

Accessibilité (RGAA / WCAG 2.1 AA) :
  - chaque champ a un libellé explicite et une aide contextuelle,
  - l'information n'est jamais portée par la couleur seule (niveau écrit + icône texte),
  - les graphiques ont une alternative textuelle (tableau de données),
  - thème à fort contraste (.streamlit/config.toml), navigation clavier native.
Sécurité : authentification JWT, aucun secret côté client, messages d'erreur génériques.
"""
from __future__ import annotations

from datetime import date

import pandas as pd
import streamlit as st

from predibike.app.api_client import ApiError, PrediBikeClient

st.set_page_config(page_title="PrediBike - Risque vélo", page_icon="🚲", layout="wide")

LUM = {1: "Plein jour", 2: "Crépuscule ou aube", 3: "Nuit sans éclairage public", 4: "Nuit, éclairage éteint", 5: "Nuit avec éclairage public"}
ATM = {1: "Normale", 2: "Pluie légère", 3: "Pluie forte", 4: "Neige / grêle", 5: "Brouillard", 6: "Vent fort", 7: "Temps éblouissant", 8: "Temps couvert"}
SURF = {1: "Normale", 2: "Mouillée", 3: "Flaques", 4: "Inondée", 5: "Enneigée", 6: "Boue", 7: "Verglacée", 8: "Corps gras"}
INT = {1: "Hors intersection", 2: "Intersection en X", 3: "Intersection en T", 4: "Intersection en Y", 5: "Plus de 4 branches", 6: "Giratoire", 7: "Place", 8: "Passage à niveau", 9: "Autre"}
CATR = {1: "Autoroute", 2: "Route nationale", 3: "Route départementale", 4: "Voie communale", 7: "Route de métropole urbaine", 9: "Autre"}
VOSP = {0: "Aucune voie réservée", 1: "Piste cyclable", 2: "Bande cyclable", 3: "Voie réservée bus/autre"}
NIVEAU_ICONE = {"faible": "🟢 FAIBLE", "modéré": "🟠 MODÉRÉ", "élevé": "🔴 ÉLEVÉ"}


def client() -> PrediBikeClient:
    return PrediBikeClient(token=st.session_state.get("token"))


def page_login() -> None:
    st.title("PrediBike")
    st.write("Outil d'aide à la décision pour prioriser les aménagements cyclables des communes de Rhône-Alpes.")
    with st.form("login"):
        email = st.text_input("Adresse e-mail professionnelle", autocomplete="username")
        password = st.text_input("Mot de passe", type="password", autocomplete="current-password")
        ok = st.form_submit_button("Se connecter")
    if ok:
        try:
            st.session_state["token"] = PrediBikeClient().login(email, password)
            st.rerun()
        except ApiError as err:
            st.error(str(err))
    st.caption("Données personnelles : seule votre adresse e-mail est conservée (gestion des accès). "
               "Durée de conservation : 3 ans après la dernière connexion. Contact DPO : dpo@predibike.fr")


@st.cache_data(ttl=600, show_spinner=False)
def load_communes(token: str) -> pd.DataFrame:
    return pd.DataFrame(PrediBikeClient(token=token).communes())


def page_prediction() -> None:
    st.header("Estimer le risque d'accident vélo d'un lieu")
    communes = load_communes(st.session_state["token"])
    labels = {f"{r.nom} ({r.code_insee})": r.code_insee for r in communes.itertuples()}
    with st.form("prediction"):
        c1, c2, c3 = st.columns(3)
        with c1:
            commune_label = st.selectbox("Commune", list(labels), help="Commune où se situe l'aménagement envisagé")
            jour = st.date_input("Date de référence", value=date.today(), format="DD/MM/YYYY")
            heure = st.slider("Heure de passage", 0, 23, 18, help="Heure de forte fréquentation à étudier")
        with c2:
            lum = st.selectbox("Luminosité", list(LUM), format_func=LUM.get)
            atm = st.selectbox("Conditions météo", list(ATM), format_func=ATM.get)
            surf = st.selectbox("État de la chaussée", list(SURF), format_func=SURF.get)
        with c3:
            catr = st.selectbox("Type de route", list(CATR), index=3, format_func=CATR.get)
            intersection = st.selectbox("Intersection", list(INT), format_func=INT.get)
            vosp = st.selectbox("Aménagement cyclable existant", list(VOSP), format_func=VOSP.get)
            vma = st.select_slider("Vitesse maximale autorisée (km/h)", [20, 30, 50, 70, 80, 90, 110], value=50)
            agg = st.radio("Localisation", [2, 1], format_func=lambda v: "En agglomération" if v == 2 else "Hors agglomération", horizontal=True)
        submitted = st.form_submit_button("Calculer le score de risque", type="primary")

    if submitted:
        payload = {"code_insee": labels[commune_label], "date": jour.isoformat(), "heure": heure, "lum": lum, "atm": atm,
                   "surf": surf, "agg": agg, "intersection": intersection, "catr": catr, "vosp": vosp, "vma": vma}
        try:
            st.session_state["last"] = client().predict_lieu(payload)
        except ApiError as err:
            st.error(str(err))

    res = st.session_state.get("last")
    if res:
        st.subheader(f"Résultat pour {res['commune']}")
        m1, m2, m3 = st.columns(3)
        m1.metric("Score de risque (0-100)", res["score_risque"])
        m2.metric("Niveau de risque", NIVEAU_ICONE[res["niveau"]])
        m3.metric("Probabilité d'accident grave", f"{res['proba_grave']:.0%}")
        st.progress(res["score_risque"] / 100, text=f"Score {res['score_risque']} sur 100 - niveau {res['niveau']}")
        st.caption(f"Le score situe ce lieu par rapport aux accidents vélo historiques de la région "
                   f"(percentile). Modèle : {res['version_modele']}.")
        st.markdown("#### Recommandations d'aménagement (par priorité)")
        st.table(pd.DataFrame(res["recommandations"]).rename(columns={
            "priorite": "Priorité", "titre": "Action", "detail": "Détail", "cout": "Coût indicatif"
        })[["Priorité", "Action", "Détail", "Coût indicatif"]])
        with st.expander("Cette estimation vous a-t-elle été utile ?"):
            utile = st.radio("Avis", ["Oui", "Non"], horizontal=True)
            commentaire = st.text_area("Commentaire (facultatif, sans donnée personnelle)", max_chars=500)
            if st.button("Envoyer mon avis"):
                try:
                    client().feedback(res["id_prediction"], utile == "Oui", commentaire or None)
                    st.success("Merci, votre avis a été enregistré.")
                except ApiError as err:
                    st.error(str(err))


def page_dashboard() -> None:
    st.header("Accidentologie vélo par commune")
    communes = load_communes(st.session_state["token"])
    labels = {f"{r.nom} ({r.code_insee})": r.code_insee for r in communes.itertuples()}
    code = labels[st.selectbox("Commune à analyser", list(labels))]
    try:
        stats = client().stats_commune(code)
        acc = pd.DataFrame(client().accidents(code)["items"])
    except ApiError as err:
        st.error(str(err))
        return
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Accidents vélo (2020-2024)", stats["nb_accidents_velo"])
    c2.metric("Dont graves", stats["nb_accidents_graves"])
    c3.metric("Pour 10 000 habitants", stats["accidents_pour_10k_hab"])
    c4.metric("Km d'aménagements recensés", round(stats["km_amenagements"], 1))
    if stats["accidents_par_annee"]:
        serie = pd.DataFrame({"Année": list(stats["accidents_par_annee"]), "Accidents": list(stats["accidents_par_annee"].values())})
        st.bar_chart(serie, x="Année", y="Accidents")
        with st.expander("Données du graphique (alternative textuelle)"):
            st.dataframe(serie, hide_index=True)
    if not acc.empty and acc["latitude"].notna().any():
        st.markdown("Localisation des accidents (points)")
        st.map(acc.dropna(subset=["latitude", "longitude"]), latitude="latitude", longitude="longitude", size=20)


def page_about() -> None:
    st.header("À propos et accessibilité")
    try:
        info = client().model_info()
        st.write(f"Modèle servi : **{info['version']}** ({info['famille']}, source {info['source']}).")
    except ApiError as err:
        st.warning(str(err))
    st.markdown(
        "- Sources : BAAC (ONISR, data.gouv.fr), Open-Meteo, BNAC (Geovelo, data.gouv.fr), INSEE (geo.api.gouv.fr).\n"
        "- Le score est un **élément d'objectivation** : il ne remplace pas l'arbitrage politique ou technique.\n"
        "- Déclaration d'accessibilité : conformité partielle RGAA 4.1 (voir docs/accessibilite.md)."
    )


def main() -> None:
    if "token" not in st.session_state:
        page_login()
        return
    with st.sidebar:
        st.markdown("## PrediBike")
        page = st.radio("Navigation", ["Prédiction", "Tableau de bord", "À propos"])
        if st.button("Se déconnecter"):
            st.session_state.clear()
            st.rerun()
    {"Prédiction": page_prediction, "Tableau de bord": page_dashboard, "À propos": page_about}[page]()


main()
