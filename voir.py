#!/usr/bin/env python3
"""Affiche les opérations importées. Usage : python3 voir.py"""
import sqlite3
import sys
from pathlib import Path

from importer_sg import BASE


def voir(base):
    if not Path(base).exists():
        sys.exit("Aucune base : importez d'abord un relevé.")
    db = sqlite3.connect(base)
    for date, centimes, libelle in db.execute("SELECT date, centimes, libelle FROM operation ORDER BY date"):
        print(date, f"{centimes / 100:10.2f}", libelle[:80])
    db.close()


if __name__ == "__main__":
    voir(sys.argv[1] if len(sys.argv) > 1 else BASE)
