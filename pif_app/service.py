"""Service d'intégration partagé par l'interface et les tests de bout en bout."""

from __future__ import annotations

from datetime import date

from pif_app.loaders import charger_adp, charger_af, charger_configuration
from pif_app.pipeline import ResultatPipeline, executer_pipeline


def traiter_octets(
    af_octets: bytes | None,
    adp_octets: bytes | None,
    config_octets: bytes | None,
    debut: date | None = None,
    fin: date | None = None,
) -> ResultatPipeline:
    """Traite les fichiers chargés par l'interface sans accès au disque."""
    af = charger_af(af_octets) if af_octets is not None else None
    adp = charger_adp(adp_octets) if adp_octets is not None else None
    sat5, sat6 = charger_configuration(config_octets) if config_octets else ([], [])
    return executer_pipeline(af, adp, sat5, sat6, debut, fin)
