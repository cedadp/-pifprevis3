"""Chargement, validation de schéma et configuration des classeurs."""

from __future__ import annotations

from hashlib import sha256
from io import BytesIO
from pathlib import Path

import pandas as pd

from pif_app.config import (
    COLONNES_ADP_SOURCE,
    COLONNES_AF_SOURCE,
    NOM_FEUILLE_AF,
    NOM_FEUILLE_CONFIG,
)


class ErreurSchema(ValueError):
    """Erreur lisible de feuille ou de colonnes attendues."""


def empreinte(contenu: bytes) -> str:
    """Retourne une clé stable basée sur l'intégralité des octets chargés."""
    return sha256(contenu).hexdigest()


def _lire_excel(contenu: bytes, feuille: str | int = 0) -> pd.DataFrame:
    """Lit un classeur Excel en mémoire sans dépendre du disque serveur."""
    try:
        return pd.read_excel(BytesIO(contenu), sheet_name=feuille, engine="openpyxl")
    except (ValueError, OSError, ImportError) as exc:
        raise ErreurSchema(
            f"Lecture Excel impossible (feuille {feuille!r}) : {exc}"
        ) from exc


def _verifier_colonnes(df: pd.DataFrame, requises: list[str], source: str) -> None:
    """Signale explicitement les colonnes obligatoires absentes."""
    absentes = [col for col in requises if col not in df.columns]
    if absentes:
        raise ErreurSchema(
            f"Schéma {source} invalide : colonnes absentes : {', '.join(absentes)}"
        )


def charger_af(contenu: bytes) -> pd.DataFrame:
    """Lit la feuille AF de référence et vérifie son schéma minimum."""
    df = _lire_excel(contenu, NOM_FEUILLE_AF)
    _verifier_colonnes(df, COLONNES_AF_SOURCE, "AF / Programme brut")
    return df[COLONNES_AF_SOURCE].copy()


def charger_adp(contenu: bytes) -> pd.DataFrame:
    """Lit la première feuille ADP et valide les champs requis par le pipeline."""
    df = _lire_excel(contenu, 0)
    _verifier_colonnes(df, COLONNES_ADP_SOURCE, "ADP / première feuille")
    return df.copy()


def charger_configuration(contenu: bytes) -> tuple[list[str], list[str]]:
    """Charge sat5/sat6 et émet une erreur claire si l'onglet ou les champs manquent."""
    df = _lire_excel(contenu, NOM_FEUILLE_CONFIG)
    _verifier_colonnes(df, ["sat5", "sat6"], f"configuration / {NOM_FEUILLE_CONFIG}")
    nettoyer = lambda serie: [str(v).strip() for v in serie.dropna() if str(v).strip()]
    return nettoyer(df["sat5"]), nettoyer(df["sat6"])


def charger_configuration_fichier(chemin: str | Path) -> tuple[list[str], list[str]]:
    """Charge le fichier de configuration fourni avec le projet."""
    try:
        return charger_configuration(Path(chemin).read_bytes())
    except OSError as exc:
        raise ErreurSchema(
            f"Fichier de configuration inaccessible : {chemin} ({exc})"
        ) from exc
