"""Interface Streamlit française, séparée des règles et du pipeline."""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

import pandas as pd
import streamlit as st

RACINE = Path(__file__).resolve().parent
if str(RACINE) not in sys.path:
    sys.path.insert(0, str(RACINE))

from pif_app.config import MIME_XLSX
from pif_app.export import creer_excel
from pif_app.service import traiter_octets

st.set_page_config(page_title="Concaténation PIF", page_icon="✈️", layout="wide")
st.markdown(
    "<style>.block-container{padding-top:1.5rem}.stMetric{border:1px solid #e7edf3;padding:.7rem;border-radius:10px;background:#fff}</style>",
    unsafe_allow_html=True,
)
st.title("✈️ Programmes de vol · concaténation")
st.caption("Air France + ADP — préparation du programme consolidé")

with st.sidebar:
    st.header("Dépôts & paramètres")
    af_fichier = st.file_uploader("Programme AF (.xlsx)", type=["xlsx"], key="af")
    adp_fichier = st.file_uploader("Programme ADP (.xlsx)", type=["xlsx"], key="adp")
    config_defaut = RACINE / "fichier_config_PIF.xlsx"
    config_upload = st.file_uploader(
        "Configuration (facultatif)", type=["xlsx"], key="config"
    )
    if config_upload:
        contenu_config = config_upload.getvalue()
    elif config_defaut.exists():
        contenu_config = config_defaut.read_bytes()
    else:
        contenu_config = None
        st.warning(
            "Configuration absente : les règles satellites ne seront pas appliquées."
        )
    if af_fichier or adp_fichier:
        bornes = st.checkbox("Choisir une période de traitement", value=False)
        debut = fin = None
        if bornes:
            col1, col2 = st.columns(2)
            debut = col1.date_input("Du", value=date(2026, 1, 1))
            fin = col2.date_input("Au", value=date.today())
        lancer = st.button(
            "Lancer le traitement", type="primary", use_container_width=True
        )
    else:
        st.info("Déposez au moins un programme.")
        lancer = False

if lancer:
    try:
        resultat = traiter_octets(
            af_fichier.getvalue() if af_fichier else None,
            adp_fichier.getvalue() if adp_fichier else None,
            contenu_config,
            debut,
            fin,
        )
        if debut and fin and debut > fin:
            st.error("La date de début doit précéder la date de fin.")
        else:
            st.session_state["resultat_concat"] = resultat
            st.session_state["programme_concat"] = resultat.donnees
            st.session_state["lignes_ecartees"] = resultat.ecartes
            st.success(
                "Concaténation terminée. Le résultat est conservé dans la session."
            )
    except (ValueError, KeyError) as exc:
        st.error(f"Traitement impossible : {exc}")

resultat = st.session_state.get("resultat_concat")
labels = [
    "1 · Concaténation",
    "2 · Affectation — à venir",
    "3 · Traitement — à venir",
    "4 · Visualisation — à venir",
    "5 · Export métier — à venir",
]
onglets = st.tabs(labels)
with onglets[0]:
    if resultat is None:
        st.info(
            "Chargez un programme dans la barre latérale, puis lancez le traitement."
        )
    else:
        debut_donnees, fin_donnees = resultat.plages_sources.get(
            "AF", resultat.plages_sources.get("ADP", (None, None))
        )
        dates = pd.to_datetime(resultat.donnees["Local Date"], errors="coerce").dropna()
        periode = (
            f"{dates.min().date()} – {dates.max().date()}"
            if not dates.empty
            else "Indisponible"
        )
        m1, m2, m3, m4, m5 = st.columns(5)
        m1.metric("Vols AF chargés", resultat.entrees.get("AF", 0))
        m2.metric("Vols ADP chargés", resultat.entrees.get("ADP", 0))
        m3.metric("Vols en sortie", len(resultat.donnees))
        pax = pd.to_numeric(resultat.donnees["PAX TOT"], errors="coerce").sum()
        m4.metric("PAX TOT", f"{pax:,.0f}".replace(",", " "))
        m5.metric("Lignes écartées", len(resultat.ecartes))
        st.caption(f"Période de sortie : {periode}")
        for alerte in resultat.alertes:
            st.warning(alerte)
        if resultat.ecartes.empty:
            st.success("Aucune ligne écartée.")
        else:
            st.warning(
                f"{len(resultat.ecartes)} ligne(s) écartée(s) : {resultat.ecartes['Motif rejet'].value_counts().to_dict()}"
            )
            st.download_button(
                "Télécharger les lignes écartées",
                creer_excel(resultat.ecartes),
                "lignes_ecartees.xlsx",
                MIME_XLSX,
            )
        st.subheader("Aperçu du programme concaténé")
        st.dataframe(
            resultat.donnees.head(100), use_container_width=True, hide_index=True
        )
        st.download_button(
            "Télécharger le programme concaténé",
            creer_excel(resultat.donnees),
            "pgrm_complet.xlsx",
            MIME_XLSX,
            type="primary",
        )
with onglets[1]:
    st.info(
        "Étape Affectation — à venir : préparation à la comparaison scénario A / scénario B."
    )
with onglets[2]:
    st.info("Étape Traitement — à venir. Aucune logique métier n'est implémentée ici.")
with onglets[3]:
    st.info(
        "Étape Visualisation — à venir. Aucune logique métier n'est implémentée ici."
    )
with onglets[4]:
    st.info(
        "Étape Export métier — à venir. Aucune logique métier n'est implémentée ici."
    )
