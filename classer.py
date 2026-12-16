"""Classe les opérations à partir de règles par mots-clés."""
import re
import unicodedata
from datetime import date
from pathlib import Path

ICI = Path(__file__).parent
FICHIERS_REGLES = [ICI / "data" / "corrections.txt", ICI / "data" / "regles_perso.txt", ICI / "regles.txt"]  # ordre = priorité


SERVICES = ("SPOTIFY", "GOOGLE ONE")


def normaliser(texte):
    """Majuscules sans accents : 'Péage' et 'PEAGE' deviennent identiques."""
    decompose = unicodedata.normalize("NFD", texte.upper().replace("*", " "))
    return " ".join("".join(c for c in decompose if not unicodedata.combining(c)).split())


def charger_regles(fichiers=FICHIERS_REGLES):
    regles = []
    for fichier in fichiers:
        if not Path(fichier).exists():
            continue
        for ligne in Path(fichier).read_text(encoding="utf-8").splitlines():
            if ligne.startswith("#") or ":" not in ligne:
                continue
            categorie, mots = ligne.split(":", 1)
            choix = [re.escape(normaliser(m.strip())) for m in mots.split(",") if m.strip()]
            if choix:
                motif = re.compile(rf"(?<![A-Z0-9])(?:{'|'.join(choix)})(?![A-Z0-9])")
                regles.append((categorie.strip().lower(), motif))
    return regles


def classer(libelle, centimes, regles):
    texte = normaliser(libelle)
    for categorie, motif in regles:
        if motif.search(texte):
            return categorie
    return "revenus" if centimes > 0 else "autres"


def commercant(libelle):
    """Extrait un nom stable : sans numéro de carte, date, ni référence."""
    parties = [p.strip() for p in libelle.split("|")]
    nom = re.sub(r"^CARTE \w?\d{4}( \d\d/\d\d)?\s*", "", parties[0])
    if re.match(r"(\d+ )?(PRELEVEMENT|VIR)\b", normaliser(nom)):
        tiers = [p for p in parties[1:] if re.match(r"(DE|POUR):", normaliser(p))]
        if tiers:
            nom = tiers[0].split(":", 1)[1]
    nom = re.sub(r"([\s*]+[^\s*]*\d[^\s*]*)+$", "", " ".join(nom.split()))
    nom = normaliser(nom)
    # Services dont le libellé change d'un mois à l'autre.
    return next((service for service in SERVICES if service in nom), nom) or "INCONNU"


def virements_internes(operations):
    """Indices des paires : montants opposés, deux banques, 3 jours d'écart au plus."""
    internes = set()
    for i, sortie in enumerate(operations):
        if sortie["centimes"] >= 0 or "VIR" not in normaliser(sortie["libelle"]):
            continue
        for j, entree in enumerate(operations):
            ecart = date.fromisoformat(entree["date"]) - date.fromisoformat(sortie["date"])
            if (j not in internes and entree["banque"] != sortie["banque"]
                    and entree["centimes"] == -sortie["centimes"] and abs(ecart.days) <= 3):
                internes |= {i, j}
                break
    return internes


def categoriser(operations, regles):
    """Ajoute la clé 'categorie'. Un revenu reçu n'est jamais masqué comme virement interne."""
    internes = virements_internes(operations)
    for i, o in enumerate(operations):
        categorie = classer(o["libelle"], o["centimes"], regles)
        revenu_recu = categorie == "revenus" and o["centimes"] > 0 and any(
            c == "revenus" and motif.search(normaliser(o["libelle"])) for c, motif in regles)
        o["categorie"] = "interne" if i in internes and not revenu_recu else categorie
    return operations


def abonnements(operations):
    """[(commerçant, dernier montant, hausse)] pour les dépenses revenant chaque mois."""
    groupes = {}
    for o in sorted(operations, key=lambda o: o["date"]):
        if o["centimes"] < 0:
            groupes.setdefault(commercant(o["libelle"]), []).append(o)
    fin = max((date.fromisoformat(o["date"]) for o in operations), default=None)
    trouves = []
    for nom, liste in groupes.items():
        if (fin - date.fromisoformat(liste[-1]["date"])).days > 45:
            continue  # plus actif
        # On remonte depuis le dernier paiement tant que le rythme reste mensuel.
        serie = 1
        for a, b in reversed(list(zip(liste, liste[1:]))):
            ecart = (date.fromisoformat(b["date"]) - date.fromisoformat(a["date"])).days
            if not (25 <= ecart <= 35 and abs(b["centimes"] - a["centimes"]) <= 0.2 * abs(a["centimes"])):
                break
            serie += 1
        if serie >= 3:
            avant, dernier = liste[-2], liste[-1]
            trouves.append((nom, -dernier["centimes"], max(0, avant["centimes"] - dernier["centimes"])))
    return trouves
