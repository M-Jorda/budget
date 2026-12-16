#!/usr/bin/env python3
"""Compare un mois aux plafonds. Usage : python3 suivi.py [AAAA-MM] (dernier mois par défaut)"""
import sqlite3
import sys

from classer import ICI, categoriser, charger_regles
from importer_sg import BASE

HORS_DEPENSES = {"revenus", "épargne", "interne", "exceptionnel"}


def charger_plafonds(texte):
    """'categorie = euros' -> {categorie: centimes}."""
    plafonds = {}
    for ligne in texte.splitlines():
        if "=" in ligne and not ligne.startswith("#"):
            nom, valeur = ligne.split("=", 1)
            plafonds[nom.strip().lower()] = round(float(valeur.replace(",", ".")) * 100)
    return plafonds


def comparer(depenses, plafonds):
    """[(categorie, dépensé, plafond, dépassement)], pires dépassements d'abord."""
    lignes = [(c, depenses.get(c, 0), plafonds.get(c, 0), max(0, depenses.get(c, 0) - plafonds.get(c, 0)))
              for c in sorted(set(depenses) | (set(plafonds) - {"revenu"}))]
    return sorted(lignes, key=lambda l: (-l[3], -l[1]))


def main(mois=""):
    db = sqlite3.connect(BASE)
    db.row_factory = sqlite3.Row
    operations = [dict(l) for l in db.execute("SELECT banque, date, libelle, centimes FROM operation")]
    db.close()
    categoriser(operations, charger_regles())
    mois = mois or max(o["date"] for o in operations)[:7]
    du_mois = [o for o in operations if o["date"].startswith(mois)]
    if not du_mois:
        sys.exit("Aucune opération ce mois-là.")

    depenses = {}
    for o in du_mois:
        if o["categorie"] not in HORS_DEPENSES:
            depenses[o["categorie"]] = depenses.get(o["categorie"], 0) - o["centimes"]
    plafonds = charger_plafonds((ICI / "data" / "budgets.txt").read_text(encoding="utf-8"))

    print(f"Suivi {mois} (opérations jusqu'au {max(o['date'] for o in du_mois)})\n")
    print(f"{'catégorie':28}{'dépensé':>10}{'plafond':>10}{'en trop':>10}")
    for categorie, depense, plafond, trop in comparer(depenses, plafonds):
        print(f"{categorie:28}{depense / 100:10.2f}{plafond / 100:10.2f}" + (f"{trop / 100:10.2f}" if trop else ""))
    total, revenu = sum(depenses.values()), plafonds["revenu"]
    print(f"\nDépensé : {total / 100:.2f} € pour un revenu de référence de {revenu / 100:.2f} €")
    print(f"Marge : {(revenu - total) / 100:.2f} €")


if __name__ == "__main__":
    main(*sys.argv[1:2])
