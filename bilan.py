#!/usr/bin/env python3
"""Bilan par catégorie. Usage : python3 bilan.py [AAAA-MM]"""
import sqlite3
import sys

from classer import abonnements, categoriser, charger_regles, commercant
from importer_sg import BASE


def euros(centimes):
    return f"{centimes / 100:10.2f} €"


def main(mois=""):
    if not BASE.exists():
        sys.exit("Aucune base : importez d'abord un relevé.")
    db = sqlite3.connect(BASE)
    db.row_factory = sqlite3.Row
    operations = [dict(l) for l in db.execute("SELECT banque, date, libelle, centimes FROM operation")]
    db.close()

    categoriser(operations, charger_regles())
    externes = [o for o in operations if o["categorie"] != "interne"]
    periode = [o for o in externes if o["date"].startswith(mois)]
    if not periode:
        sys.exit("Aucune opération sur cette période.")

    print(f"Période : {min(o['date'] for o in periode)} au {max(o['date'] for o in periode)}\n")
    totaux = {}
    for o in periode:
        totaux[o["categorie"]] = totaux.get(o["categorie"], 0) + o["centimes"]
    revenus, epargne = totaux.pop("revenus", 0), totaux.pop("épargne", 0)
    exceptionnel = totaux.pop("exceptionnel", 0)
    apports = sum(o["centimes"] for o in operations if o["categorie"] == "interne" and o["date"].startswith(mois))
    for categorie, total in sorted(totaux.items(), key=lambda t: t[1]):
        print(f"{categorie:28}{euros(total)}")
    depenses = sum(totaux.values())
    print(f"\n{'Dépenses courantes':28}{euros(depenses)}")
    print(f"{'Revenus':28}{euros(revenus)}")
    print(f"{'Mis en épargne':28}{euros(-epargne)}")
    courant = revenus + depenses + epargne
    print(f"{'RESTE COURANT':28}{euros(courant)}")
    print(f"\n{'Exceptionnel (net)':28}{euros(exceptionnel)}")
    print(f"{'Virements internes (N26)':28}{euros(apports)}")
    print(f"{'VARIATION DU COMPTE':28}{euros(courant + exceptionnel + apports)}")

    print("\nAbonnements détectés (sur tout l'historique) :")
    for nom, montant, hausse in abonnements([o for o in externes if o["categorie"] != "épargne"]):
        print(f"  {nom[:35]:35}{euros(montant)}" + (f"  hausse de {euros(hausse).strip()}" if hausse else ""))
    if not abonnements([o for o in externes if o["categorie"] != "épargne"]):
        print("  aucun (il faut au moins deux mois de relevés)")

    inconnus = {}
    for o in periode:
        if o["categorie"] == "autres":
            nombre, total = inconnus.get(commercant(o["libelle"]), (0, 0))
            inconnus[commercant(o["libelle"])] = (nombre + 1, total + o["centimes"])
    print("\nNon reconnus (classés dans « autres ») :")
    for nom, (nombre, total) in sorted(inconnus.items(), key=lambda t: t[1][1]):
        print(f"  {nom[:35]:35}{nombre:3} x {euros(total)}")

    reconnues = len(periode) - sum(n for n, _ in inconnus.values())
    print(f"\nReconnues : {reconnues} sur {len(periode)} opérations")


if __name__ == "__main__":
    main(*sys.argv[1:2])
