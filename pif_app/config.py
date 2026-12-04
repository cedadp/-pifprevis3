"""Constantes et schémas métier de la concaténation PIF."""

NOM_FEUILLE_AF = "Programme brut"
NOM_FEUILLE_CONFIG = "dispatch_sat"
NOM_FEUILLE_EXPORT = "pgrm_complet"
COLONNES_AF_SOURCE = [
    "A/D",
    "Cie Ope",
    "Num Vol",
    "Porteur",
    "Type Avion",
    "Prov Dest",
    "Affectation",
    "Service emb/deb",
    "Local Date",
    "Semaine",
    "Jour",
    "Scheduled Local Time 2",
    "Plage",
    "Pax LOC TOT",
    "Pax CNT TOT",
    "PAX TOT",
]
COLONNES_ADP_SOURCE = [
    "sens",
    "Jour",
    "Horaire théorique",
    "Etat du vol",
    "Code IATA compagnie",
    "Numéro de vol",
    "Code aéroport IATA proche",
    "Sous-type avion",
    "Terminal_format_saria",
    "Nombre de passagers prévisionnels",
]
RENOMMAGES_ADP = {
    "sens": "A/D",
    "Jour": "Local Date",
    "Nombre de passagers prévisionnels": "PAX TOT",
    "Terminal_format_saria": "Libellé terminal",
    "Numéro de vol": "Num Vol",
    "Code IATA compagnie": "Cie Ope",
    "Code aéroport IATA proche": "Prov Dest",
    "Sous-type avion": "Sous-type avion",
}
RENOMMAGES_AF = {
    "Type Avion": "Sous-type avion",
    "Jour": "Jour (nb)",
    "Service emb/deb": "Libellé terminal",
    "Scheduled Local Time 2": "Horaire théorique",
}
MAPPING_TERMINAUX = {
    **{f"C2{x}": f"Terminal 2{x}" for x in "ABCDEFG"},
    "C1": "Terminal 1",
    "CT": "Terminal 3",
}
TERMINAUX_AF = {"Terminal 2E", "Terminal 2F", "Terminal 2G"}
COLONNES_SORTIE = [
    "A/D",
    "Cie Ope",
    "Num Vol",
    "Porteur",
    "Sous-type avion",
    "Prov Dest",
    "Affectation",
    "Libellé terminal",
    "Local Date",
    "Semaine",
    "Jour (nb)",
    "Horaire théorique",
    "Plage",
    "Pax LOC TOT",
    "Pax CNT TOT",
    "PAX TOT",
    "Etat du vol",
]
MIME_XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
