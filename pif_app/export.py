"""Exports Excel en mémoire, sans écriture sur le serveur."""

from io import BytesIO

import pandas as pd

from pif_app.config import NOM_FEUILLE_EXPORT


def creer_excel(df: pd.DataFrame, feuille: str = NOM_FEUILLE_EXPORT) -> bytes:
    """Produit un classeur XLSX en mémoire sans index ni nom d'index."""
    buffer = BytesIO()
    with pd.ExcelWriter(buffer, engine="xlsxwriter") as writer:
        df.to_excel(writer, sheet_name=feuille, index=False)
        writer.sheets[feuille].freeze_panes(1, 0)
    return buffer.getvalue()
