#!/usr/bin/env python3
"""Masque un export CSV ou un relevé PDF : lettres -> x, chiffres -> 9, sauf les mots de colonnes.

Usage : python3 masquer.py entree.(csv|pdf) sortie.txt
Fonctionne en local, sans aucun accès réseau.
"""
import re
import subprocess
import sys

MOTS_GARDES = set("""
date opération operation valeur comptabilisation libellé libelle détail detail
montant débit debit crédit credit devise solde nature type compte écriture ecriture
booking value partner name iban payment reference account amount eur original
currency exchange rate
solde précédent nouveau total totaux des mouvements carte vir virement prélèvement
""".split())


def masquer_mot(m):
    mot = m.group()
    if mot.lower() in MOTS_GARDES:
        return mot
    return "x" * len(mot)


def masquer(texte):
    texte = re.sub(r"[^\W\d_]+", masquer_mot, texte)
    return re.sub(r"\d", "9", texte)


def lire(chemin):
    brut = open(chemin, "rb").read()
    if brut.startswith(b"%PDF"):
        commande = ["pdftotext", "-layout", "-enc", "UTF-8", chemin, "-"]
        return subprocess.run(commande, capture_output=True, check=True).stdout.decode("utf-8")
    try:
        return brut.decode("utf-8-sig")
    except UnicodeDecodeError:
        return brut.decode("cp1252")


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] == sys.argv[2]:
        sys.exit(__doc__)
    texte = lire(sys.argv[1])
    # Un relevé PDF a un long en-tête avant le tableau : on garde plus de lignes.
    limite = 150 if sys.argv[1].lower().endswith(".pdf") else 20
    lignes = texte.splitlines()[:limite]
    with open(sys.argv[2], "w", encoding="utf-8") as sortie:
        sortie.write(masquer("\n".join(lignes)) + "\n")
