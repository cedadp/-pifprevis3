"""Orchestration pure du chargement normalisé et journal d'audit métier."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

import pandas as pd

from pif_app.config import COLONNES_SORTIE, TERMINAUX_AF
from pif_app.rules import (
    calculer_correspondances,
    convertir_horaires,
    normaliser_adp,
    normaliser_af,
    normaliser_horaire,
    remplir_plage,
    trier_colonnes_sortie,
)


@dataclass
class ResultatPipeline:
    """Jeu de résultats et informations de contrôle affichables/téléchargeables."""

    donnees: pd.DataFrame
    ecartes: pd.DataFrame
    alertes: list[str] = field(default_factory=list)
    terminaux_inconnus: list[str] = field(default_factory=list)
    entrees: dict[str, int] = field(default_factory=dict)
    plages_sources: dict[str, tuple[date | None, date | None]] = field(
        default_factory=dict
    )
    regles_appliquees: list[str] = field(default_factory=list)


def _plage(df: pd.DataFrame) -> tuple[date | None, date | None]:
    """Calcule les bornes de date en ignorant les valeurs manquantes/non valides."""
    colonne_date = "Local Date" if "Local Date" in df else "Jour"
    dates = pd.to_datetime(
        df.get(colonne_date, pd.Series(dtype="datetime64[ns]")), errors="coerce"
    ).dropna()
    return (dates.min().date(), dates.max().date()) if not dates.empty else (None, None)


def _cle_rapprochement(df: pd.DataFrame) -> pd.Series:
    """Construit la clé sens/date/vol après normalisation minimale des zéros de tête."""
    cie = df["Cie Ope"].astype("string").str.strip()
    numeros = (
        df["Num Vol"].astype("string").str.replace(r"\.0$", "", regex=True).str.strip()
    )
    # La source ADP inclut parfois le code compagnie dans le numéro de vol.
    paires = zip(cie.fillna(""), numeros.fillna(""))
    vols = [
        numero[len(compagnie) :]
        if compagnie and numero.upper().startswith(compagnie.upper())
        else numero
        for compagnie, numero in paires
    ]
    vol = pd.Series(vols, index=df.index, dtype="string").str.lstrip("0")
    datevol = pd.to_datetime(df["Local Date"], errors="coerce").dt.strftime("%Y-%m-%d")
    return df["A/D"].astype("string").str.strip() + "|" + datevol + "|" + cie + vol


def executer_pipeline(
    af: pd.DataFrame | None = None,
    adp: pd.DataFrame | None = None,
    sat5: list[str] | None = None,
    sat6: list[str] | None = None,
    debut: date | None = None,
    fin: date | None = None,
) -> ResultatPipeline:
    """Applique uniquement les règles des sources chargées et retourne les rejets."""
    if af is None and adp is None:
        raise ValueError("Chargez au moins un programme AF ou ADP avant le traitement.")
    sat5, sat6 = sat5 or [], sat6 or []
    alertes: list[str] = []
    inconnus: list[str] = []
    entrees: dict[str, int] = {}
    plages: dict[str, tuple[date | None, date | None]] = {}
    af_norm = None
    adp_norm = None
    morceaux: list[pd.DataFrame] = []
    if af is not None:
        entrees["AF"] = len(af)
        plages["AF"] = _plage(af)
        af_norm = normaliser_af(af)
        morceaux.append(af_norm)
    if adp is not None:
        entrees["ADP"] = len(adp)
        plages["ADP"] = _plage(adp)
        adp_norm, codes = normaliser_adp(adp)
        inconnus.extend(codes)
        morceaux.append(adp_norm)

    # R5 : intersection stricte sur deux périodes qui se recouvrent; sans recouvrement, avertir et continuer sans tronquer.
    if debut is None and fin is None and af is not None and adp is not None:
        bornes = [p for p in plages.values() if p[0] is not None and p[1] is not None]
        commun_debut = max(p[0] for p in bornes)
        commun_fin = min(p[1] for p in bornes)
        if commun_debut <= commun_fin:
            debut, fin = commun_debut, commun_fin
        else:
            alertes.append(
                "Les périodes AF et ADP ne se recouvrent pas ; traitement poursuivi sans troncature."
            )
    if debut is not None or fin is not None:
        debut = debut or date.min
        fin = fin or date.max
        if af_norm is not None:
            dt_af = pd.to_datetime(af_norm["Local Date"], errors="coerce").dt.date
            af_norm = af_norm.loc[dt_af.between(debut, fin)].copy()
        if adp_norm is not None:
            dt_adp = pd.to_datetime(adp_norm["Local Date"], errors="coerce").dt.date
            adp_norm = adp_norm.loc[dt_adp.between(debut, fin)].copy()
        morceaux = [df for df in (af_norm, adp_norm) if df is not None]
    # R6 : exclusion ADP 2E/2F/2G seulement si le programme AF est présent.
    if af_norm is not None and adp_norm is not None:
        hors_perimetre = af_norm["Libellé terminal"].isin(TERMINAUX_AF)
        if hors_perimetre.any():
            alertes.append(
                f"{int(hors_perimetre.sum())} vol(s) AF sont affectés en 2E/2F/2G ; vérifier les lignes ADP correspondantes (ADP prioritaire pour ce périmètre)."
            )
        # Rapprochement informatif avant le filtre ADP 2E/2F/2G, sans supprimer ni dédoublonner.
        cle_af, cle_adp = _cle_rapprochement(af_norm), _cle_rapprochement(adp_norm)
        commun = set(cle_af.dropna()) & set(cle_adp.dropna())
        if commun:
            vols_communs = ", ".join(sorted(commun))
            alertes.append(
                f"{len(commun)} vol(s) apparaissent dans AF et ADP ({vols_communs}) ; aucun dédoublonnage n'est appliqué."
            )
        if commun:
            a = af_norm.loc[cle_af.isin(commun)].assign(
                _cle=cle_af[cle_af.isin(commun)].values
            )
            b = adp_norm.loc[cle_adp.isin(commun)].assign(
                _cle=cle_adp[cle_adp.isin(commun)].values
            )
            ecarts_par_champ: dict[str, list[str]] = {}
            adp_map = b.drop_duplicates("_cle").set_index("_cle")
            for _, ligne in a.iterrows():
                cle = ligne["_cle"]
                if cle not in adp_map.index:
                    continue
                ligne_adp = adp_map.loc[cle]
                date_af = pd.to_datetime(ligne.get("Local Date"), errors="coerce")
                date_adp = pd.to_datetime(ligne_adp.get("Local Date"), errors="coerce")
                val_terminal_af = ligne.get("Libellé terminal")
                terminal_af = "" if pd.isna(val_terminal_af) else str(val_terminal_af).strip()
                terminal_af = {
                    "F": "Terminal 2F",
                    "G": "Terminal 2G",
                    "EL": "Terminal 2E",
                }.get(terminal_af.upper(), terminal_af)
                valeurs = {
                    "horaire": (normaliser_horaire(ligne.get("Horaire théorique")), normaliser_horaire(ligne_adp.get("Horaire théorique"))),
                    "pax": (pd.to_numeric(ligne.get("PAX TOT"), errors="coerce"), pd.to_numeric(ligne_adp.get("PAX TOT"), errors="coerce")),
                    "terminal": (terminal_af.casefold(), str(ligne_adp.get("Libellé terminal") or "").strip().casefold()),
                    "type avion": (str(ligne.get("Sous-type avion", "")).strip().casefold(), str(ligne_adp.get("Sous-type avion", "")).strip().casefold()),
                    "date": (date_af.strftime("%Y-%m-%d") if pd.notna(date_af) else None, date_adp.strftime("%Y-%m-%d") if pd.notna(date_adp) else None),
                }
                affiche = {"horaire": "Horaire théorique", "pax": "PAX TOT", "terminal": "Libellé terminal", "type avion": "Sous-type avion", "date": "Local Date"}
                for champ, (v_af, v_adp) in valeurs.items():
                    if v_af != v_adp:
                        ecarts_par_champ.setdefault(champ, []).append(
                            f"{cle} ({affiche[champ]} : AF={ligne.get(affiche[champ])!s} ; ADP={ligne_adp.get(affiche[champ])!s})"
                        )
            for champ, details in ecarts_par_champ.items():
                alertes.append(f"Écarts AF/ADP — {champ} ({len(details)}) : " + "; ".join(details))
        exclus = adp_norm["Libellé terminal"].isin(TERMINAUX_AF)
        adp_norm = adp_norm.loc[~exclus].copy()
        morceaux = [af_norm, adp_norm]

    # Les satellites s'appliquent aux lignes concaténées, sat5 étant prioritaire.
    concat = pd.concat(morceaux, ignore_index=True, sort=False)
    if "Plage" not in concat:
        concat["Plage"] = pd.NA
    concat = remplir_plage(concat)
    # R9 : les lignes sans LOC sont écartées, conformément à la règle maintenue.
    sans_loc = concat["Pax LOC TOT"].isna()
    rejets_loc = concat.loc[sans_loc].copy()
    rejets_loc["Motif rejet"] = "Pax LOC TOT vide"
    concat = concat.loc[~sans_loc].copy()
    concat = calculer_correspondances(concat)
    sat6_masque = concat["Cie Ope"].astype("string").isin(sat6)
    concat.loc[sat6_masque, "Libellé terminal"] = "Terminal 1_6"
    sat5_masque = concat["Cie Ope"].astype("string").isin(sat5)
    concat.loc[sat5_masque, "Libellé terminal"] = "Terminal 1_5"
    # R14 : parser en sécurité et journaliser chaque horaire invalide.
    concat, rejets_horaire = convertir_horaires(concat)
    rejets_horaire["Motif rejet"] = "Horaire théorique invalide ou vide"
    ecartes = pd.concat([rejets_loc, rejets_horaire], ignore_index=True, sort=False)
    donnees = trier_colonnes_sortie(concat, COLONNES_SORTIE)
    if inconnus:
        alertes.append(
            f"Codes terminaux ADP non reconnus (conservés sans transformation) : {', '.join(inconnus)}"
        )
    return ResultatPipeline(
        donnees=donnees,
        ecartes=ecartes,
        alertes=alertes,
        terminaux_inconnus=inconnus,
        entrees=entrees,
        plages_sources=plages,
        regles_appliquees=[
            "R2",
            "R3-R4",
            "R5",
            "R6",
            "R7",
            "R8",
            "R9",
            "R12",
            "R13",
            "R14",
        ],
    )
