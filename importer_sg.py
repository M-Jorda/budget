#!/usr/bin/env python3
"""Importe des relevés PDF Société Générale dans data/budget.db.

Usage : python3 importer_sg.py releve.pdf [autre.pdf ...]
N'affiche ni libellé ni montant.
"""
import re
import sqlite3
import subprocess
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

BASE = Path(__file__).parent / "data" / "budget.db"

# Montant français en fin de ligne : 4,50 / 1.234,56 / 1 234,56
MONTANT = r"\d{1,3}(?:[. ]?\d{3})*,\d{2}"
OPERATION = re.compile(rf"^\s*(\d\d/\d\d/\d{{4}})\s+(\d\d/\d\d/\d{{4}})\s+(.*?)\s{{2,}}({MONTANT})\s*\*?\s*$")


def centimes(texte):
    """Les montants sont des entiers en centimes : aucun arrondi de flottant."""
    return int(re.sub(r"\D", "", texte))


def iso(date):
    return datetime.strptime(date, "%d/%m/%Y").date().isoformat()


def analyser(texte):
    """Retourne (operations, ancien_solde, nouveau_solde) à partir du texte du PDF."""
    operations, courante = [], None
    ancien = nouveau = frontiere = None

    def signer(ligne, trouve, groupe):
        # À droite du milieu des deux titres : crédit (+), sinon débit (-).
        valeur = centimes(trouve.group(groupe))
        return valeur if trouve.end(groupe) > frontiere else -valeur

    # pdftotext sépare les pages par \f. Sur chaque page, tout ce qui précède
    # les titres de colonnes est l'en-tête (identité, numéro de compte) : ignoré.
    lignes = []
    for page in texte.split("\f"):
        contenu = page.splitlines()
        debut = next((i for i, l in enumerate(contenu) if "Débit" in l and "Crédit" in l), None)
        if debut is not None:
            lignes += contenu[debut:]

    def solde_signe(ligne, trouve):
        # Un solde peut porter un signe explicite (« - 83,76 ») : il prime sur la colonne.
        signe = ligne[:trouve.start(1)].rstrip()[-1:]
        if signe in ("-", "+"):
            return centimes(trouve.group(1)) * (-1 if signe == "-" else 1)
        return signer(ligne, trouve, 1)

    for ligne in lignes:
        if "Débit" in ligne and "Crédit" in ligne:
            fin_debit = ligne.index("Débit") + len("Débit")
            fin_credit = ligne.index("Crédit") + len("Crédit")
            frontiere = (fin_debit + fin_credit) / 2
            continue
        majuscules = ligne.upper()
        solde = re.search(rf"({MONTANT})\s*\*?\s*$", ligne)
        if "SOLDE PRÉCÉDENT" in majuscules and solde:
            ancien = solde_signe(ligne, solde)
        elif "NOUVEAU SOLDE" in majuscules and solde:
            nouveau = solde_signe(ligne, solde)
            courante = None
        elif "TOTAUX DES MOUVEMENTS" in majuscules or "***" in ligne:
            courante = None
        elif trouve := OPERATION.match(ligne):
            courante = {
                "date": iso(trouve.group(1)),
                "valeur": iso(trouve.group(2)),
                "libelle": " ".join(trouve.group(3).split()),
                "centimes": signer(ligne, trouve, 4),
            }
            operations.append(courante)
        elif ligne.strip() and len(ligne) - len(ligne.lstrip()) < 10:
            courante = None  # bas de page : la suite n'appartient plus à l'opération
        elif courante and 10 <= len(ligne) - len(ligne.lstrip()) <= 60:
            # Ligne de détail, en retrait sous l'opération.
            courante["libelle"] += " | " + " ".join(ligne.split())

    return operations, ancien, nouveau


def controler(operations, ancien, nouveau):
    """Retourne None si les comptes tombent juste, sinon la raison."""
    if not operations:
        return "aucune opération reconnue"
    if ancien is None:
        return "ancien solde introuvable"
    if nouveau is None:
        return "nouveau solde introuvable"
    if ancien + sum(o["centimes"] for o in operations) != nouveau:
        return "ancien solde + opérations différent du nouveau solde"
    return None


def enregistrer(operations, base):
    """Insère les opérations absentes et retourne leur nombre."""
    db = sqlite3.connect(base)
    db.execute("""CREATE TABLE IF NOT EXISTS operation (
        banque TEXT, date TEXT, valeur TEXT, libelle TEXT, centimes INTEGER, rang INTEGER,
        UNIQUE (banque, date, valeur, libelle, centimes, rang))""")
    vus, avant = Counter(), db.total_changes
    with db:
        for o in operations:
            cle = ("SG", o["date"], o["valeur"], o["libelle"], o["centimes"])
            vus[cle] += 1  # deuxième achat identique du jour : rang 2
            db.execute("INSERT OR IGNORE INTO operation VALUES (?,?,?,?,?,?)", (*cle, vus[cle]))
    ajoutees = db.total_changes - avant
    db.close()
    return ajoutees


def lire_pdf(fichier):
    return subprocess.run(["pdftotext", "-layout", "-enc", "UTF-8", str(fichier), "-"],
                          capture_output=True, check=True, timeout=60).stdout.decode("utf-8")


def main(fichiers):
    if not fichiers:
        sys.exit(__doc__)
    BASE.parent.mkdir(exist_ok=True)
    echecs = 0
    for numero, fichier in enumerate(fichiers, 1):
        operations, ancien, nouveau = analyser(lire_pdf(fichier))
        erreur = controler(operations, ancien, nouveau)
        if erreur:
            echecs += 1
            print(f"Fichier {numero} : REFUSÉ, {erreur} ({len(operations)} opérations lues)")
        else:
            ajoutees = enregistrer(operations, BASE)
            print(f"Fichier {numero} : soldes vérifiés, {len(operations)} opérations, {ajoutees} ajoutées")
    sys.exit(1 if echecs else 0)


if __name__ == "__main__":
    main(sys.argv[1:])
