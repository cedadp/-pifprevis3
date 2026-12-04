"""Règles pures de normalisation et de contrôle des programmes."""

from __future__ import annotations

import re
from datetime import time

import numpy as np
import pandas as pd

from pif_app.config import MAPPING_TERMINAUX, RENOMMAGES_ADP, RENOMMAGES_AF


def normaliser_af(df: pd.DataFrame) -> pd.DataFrame:
    """R2 : harmonise AF et remplace le service par F pour un départ affecté F."""
    resultat = df.copy().rename(columns=RENOMMAGES_AF)
    if "Local Date" in resultat.columns:
        resultat["Local Date"] = pd.to_datetime(resultat["Local Date"], errors="coerce")
    masque = resultat["A/D"].eq("D") & resultat["Affectation"].eq("F")
    resultat.loc[masque, "Libellé terminal"] = "F"
    resultat["Source"] = "AF"
    return resultat


def normaliser_adp(df: pd.DataFrame) -> tuple[pd.DataFrame, list[str]]:
    """R3-R4 : renomme ADP, fixe les passagers locaux à zéro et mappe les terminaux."""
    resultat = df.copy().rename(columns=RENOMMAGES_ADP)
    if "Local Date" in resultat.columns:
        resultat["Local Date"] = pd.to_datetime(resultat["Local Date"], errors="coerce")
    resultat["Pax LOC TOT"] = 0
    resultat["Pax CNT TOT"] = 0
    codes = resultat["Libellé terminal"].astype("string").str.strip()
    inconnus = sorted(set(codes.dropna()) - set(MAPPING_TERMINAUX))
    resultat["Libellé terminal"] = codes.map(MAPPING_TERMINAUX).fillna(codes)
    resultat["Source"] = "ADP"
    return resultat, inconnus


def remplir_plage(df: pd.DataFrame) -> pd.DataFrame:
    """R8 : remplace les valeurs de plage manquantes par P4."""
    resultat = df.copy()
    resultat["Plage"] = resultat["Plage"].fillna("P4")
    return resultat


def calculer_correspondances(df: pd.DataFrame) -> pd.DataFrame:
    """R12 : CNT vaut PAX moins LOC si LOC est non nul, sinon zéro."""
    resultat = df.copy()
    local = pd.to_numeric(resultat["Pax LOC TOT"], errors="coerce")
    total = pd.to_numeric(resultat["PAX TOT"], errors="coerce")
    resultat["Pax CNT TOT"] = np.where(local.ne(0), total - local, 0)
    return resultat


def normaliser_horaire(valeur: object) -> str | None:
    """Normalise les heures comparées/validées en HH:MM, sinon retourne None."""
    if pd.isna(valeur):
        return None
    if isinstance(valeur, (pd.Timestamp,)) or (
        hasattr(valeur, "hour") and hasattr(valeur, "minute")
    ):
        try:
            return f"{int(valeur.hour):02d}:{int(valeur.minute):02d}"
        except (ValueError, TypeError, AttributeError):
            return None
    if isinstance(valeur, (int, float, np.integer, np.floating)):
        return None
    texte = str(valeur).strip()
    # Accepte les horodatages texte produits par certains classeurs Excel.
    if " " in texte:
        texte = texte.rsplit(" ", 1)[-1]
    correspondance = re.fullmatch(r"(\d{1,2}):(\d{2})(?::(\d{2}))?", texte)
    if not correspondance:
        return None
    try:
        heure, minute = int(correspondance.group(1)), int(correspondance.group(2))
        seconde = int(correspondance.group(3) or 0)
        if heure > 23 or minute > 59 or seconde > 59:
            return None
        return f"{heure:02d}:{minute:02d}"
    except (ValueError, TypeError):
        return None


def convertir_horaire(valeur: object) -> time | pd.NaT:
    """R14 : convertit l'heure validée par le parseur commun en objet time."""
    normalisee = normaliser_horaire(valeur)
    if normalisee is None:
        return pd.NaT
    heure, minute = map(int, normalisee.split(":"))
    return time(heure, minute)


def convertir_horaires(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """R14 : renvoie les horaires valides et journalise séparément les lignes rejetées."""
    resultat = df.copy()
    resultat["Horaire théorique"] = resultat["Horaire théorique"].map(convertir_horaire)
    masque = resultat["Horaire théorique"].notna()
    return resultat.loc[masque].copy(), resultat.loc[~masque].copy()


def trier_colonnes_sortie(df: pd.DataFrame, colonnes: list[str]) -> pd.DataFrame:
    """Fige la liste et l'ordre des colonnes de sortie sans index Excel."""
    resultat = df.copy()
    for colonne in colonnes:
        if colonne not in resultat:
            resultat[colonne] = pd.NA
    return resultat[colonnes]
