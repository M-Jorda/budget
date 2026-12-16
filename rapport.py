"""Calculs partagés par les scripts et l'API. Montants en centimes."""
import calendar
import sqlite3
from datetime import date
from pathlib import Path

from classer import ICI, abonnements, categoriser, charger_regles, commercant, normaliser
from suivi import HORS_DEPENSES, charger_plafonds, comparer

CATEGORIES = ["courses", "restaurants et livraisons", "transport", "logement", "abonnements",
              "loisirs et shopping", "santé", "frais bancaires", "voyages",
              "retraits espèces", "épargne", "exceptionnel", "interne", "revenus", "autres"]


def fichiers_regles(dossier):
    return [dossier / "corrections.txt", dossier / "regles_perso.txt", ICI / "regles.txt"]


def categories(dossier):
    """Catégories de base, plus celles ajoutées dans les règles ou les plafonds."""
    propres = {c for c, _ in charger_regles(fichiers_regles(Path(dossier)))}
    if (Path(dossier) / "budgets.txt").exists():
        propres |= set(plafonds_de(dossier)) - {"revenu"}
    return CATEGORIES + sorted(propres - set(CATEGORIES))


def mois_suivant(mois):
    annee, numero = int(mois[:4]), int(mois[5:7])
    return f"{annee + numero // 12}-{numero % 12 + 1:02}"


def rattacher(operations, regles):
    """Ajoute la clé 'mois'. Mois civil, sauf un 2e virement mensuel : il va au mois suivant."""
    pris = set()
    for o in sorted(operations, key=lambda o: o["date"]):
        o["mois"] = o["date"][:7]
        texte = normaliser(o["libelle"])
        mensuel = o["categorie"] == "revenus" and any(
            c == "revenus" and motif.search(texte) for c, motif in regles)
        if mensuel:
            while o["mois"] in pris:
                o["mois"] = mois_suivant(o["mois"])
            pris.add(o["mois"])
    return operations


def charger(dossier):
    db = sqlite3.connect(Path(dossier) / "budget.db")
    db.row_factory = sqlite3.Row
    operations = [dict(l) for l in db.execute(
        "SELECT banque, date, libelle, centimes FROM operation ORDER BY date DESC")]
    db.close()
    regles = charger_regles(fichiers_regles(Path(dossier)))
    return rattacher(categoriser(operations, regles), regles)


def resume(operations, plafonds, mois, aujourd_hui):
    du_mois = [o for o in operations if o["mois"] == mois]
    depenses = {}
    for o in du_mois:
        if o["categorie"] not in HORS_DEPENSES:
            depenses[o["categorie"]] = depenses.get(o["categorie"], 0) - o["centimes"]
    total = sum(depenses.values())
    reste = plafonds.get("revenu", 0) - total
    jours = None
    if mois == aujourd_hui.isoformat()[:7]:
        jours = calendar.monthrange(aujourd_hui.year, aujourd_hui.month)[1] - aujourd_hui.day + 1
    return {
        "mois": mois,
        "a_jour_au": max((o["date"] for o in operations), default=None),
        "revenu_reference": plafonds.get("revenu", 0),
        "revenu_recu": sum(o["centimes"] for o in du_mois if o["categorie"] == "revenus"),
        "depense": total,
        "reste": reste,
        "par_jour": max(0, reste) // jours if jours else None,
        "epargne": -sum(o["centimes"] for o in du_mois if o["categorie"] == "épargne"),
        "categories": [{"nom": c, "depense": d, "plafond": p, "depassement": t}
                       for c, d, p, t in comparer(depenses, plafonds)],
    }


def economies(operations, plafonds, mois):
    courantes = [o for o in operations if o["categorie"] not in HORS_DEPENSES]
    du_mois = [o for o in courantes if o["mois"] == mois]
    depassees = {c["nom"] for c in resume(operations, plafonds, mois, date.min)["categories"]
                 if c["depassement"]}
    pistes = {}
    for o in du_mois:
        if o["categorie"] in depassees - {"logement"} and o["centimes"] < 0:
            nom = commercant(o["libelle"])
            nombre, total = pistes.get(nom, (0, 0))
            pistes[nom] = (nombre + 1, total - o["centimes"])
    return {
        "pistes": [{"nom": n, "nombre": c, "total": t}
                   for n, (c, t) in sorted(pistes.items(), key=lambda p: -p[1][1])[:5]],
        "abonnements": [{"nom": n, "montant": m, "hausse": h} for n, m, h in abonnements(
            [o for o in courantes if o["categorie"] not in ("logement", "santé")])],
        "frais": -sum(o["centimes"] for o in du_mois
                      if o["categorie"] == "frais bancaires" and "COTISATION" not in o["libelle"]),
    }


def corriger(dossier, nom, categorie):
    """Mémorise la catégorie d'un commerçant, en remplaçant un choix précédent."""
    nom = " ".join(nom.split()).upper()
    if categorie not in categories(dossier) or len(nom) < 3 or any(c in nom for c in ",:#"):
        raise ValueError("commerçant ou catégorie invalide")
    fichier = Path(dossier) / "corrections.txt"
    choix = {}
    if fichier.exists():
        for ligne in fichier.read_text(encoding="utf-8").splitlines():
            ancienne, commercant_connu = ligne.split(": ", 1)
            choix[commercant_connu] = ancienne
    choix[nom] = categorie
    fichier.write_text("".join(f"{c}: {n}\n" for n, c in choix.items()), encoding="utf-8")


def plafonds_de(dossier):
    return charger_plafonds((Path(dossier) / "budgets.txt").read_text(encoding="utf-8"))
