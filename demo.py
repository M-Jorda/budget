#!/usr/bin/env python3
"""Crée un jeu de données entièrement inventé, pour essayer le logiciel.

Usage : python3 demo.py [dossier]   puis   BUDGET_DONNEES=[dossier] python serveur.py
"""
import shutil
import sys
from datetime import date, timedelta
from pathlib import Path

from importer_sg import enregistrer

ICI = Path(__file__).parent


def operations(aujourd_hui):
    mois = aujourd_hui.replace(day=1)
    debuts = [mois]
    for _ in range(3):
        mois = (mois - timedelta(days=1)).replace(day=1)
        debuts.append(mois)
    modele = [  # jour, centimes, libellé
        (1, 150000, "VIR RECU EMPLOYEUR FICTIF"), (2, -55000, "VIR LOYER AGENCE FICTIVE"),
        (3, -1299, "CARTE X0000 NETFLIX"), (4, -5430, "CARTE X0000 CARREFOUR FICTIF"),
        (8, -2390, "CARTE X0000 UBER EATS"), (12, -6120, "CARTE X0000 CARREFOUR FICTIF"),
        (15, -8900, "CARTE X0000 DECATHLON FICTIF"), (19, -1450, "CARTE X0000 COMMERCE INCONNU"),
    ]
    for debut in debuts:
        for jour, centimes, libelle in modele:
            quand = debut.replace(day=jour)
            if quand <= aujourd_hui:
                yield {"date": quand.isoformat(), "valeur": quand.isoformat(),
                       "centimes": centimes, "libelle": libelle}


def creer(dossier):
    dossier = Path(dossier)
    if (dossier / "budget.db").exists():
        sys.exit(f"{dossier} contient déjà une base : rien n'est modifié.")
    dossier.mkdir(parents=True, exist_ok=True)
    shutil.copy(ICI / "exemples" / "budgets.txt", dossier / "budgets.txt")
    return enregistrer(list(operations(date.today())), dossier / "budget.db")


if __name__ == "__main__":
    cible = sys.argv[1] if len(sys.argv) > 1 else "data-demo"
    print(f"{creer(cible)} opérations inventées dans {cible}/")
