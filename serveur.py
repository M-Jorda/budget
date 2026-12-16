"""API du budget. Lancer : BUDGET_HOTE=<ip tailscale> .venv/bin/python serveur.py"""
import os
import secrets
import subprocess
import tempfile
from datetime import date
from pathlib import Path

from fastapi import Depends, FastAPI, Header, HTTPException, UploadFile
from pydantic import BaseModel

import rapport
from classer import ICI, commercant
from importer_sg import analyser, controler, enregistrer, lire_pdf

TAILLE_MAX = 5 * 1024 * 1024


def lire_jeton(dossier):
    fichier = dossier / "jeton"
    if not fichier.exists():
        dossier.mkdir(exist_ok=True)
        fichier.touch(mode=0o600)
        fichier.write_text(secrets.token_urlsafe(32))
    return fichier.read_text().strip()


class Correction(BaseModel):
    commercant: str
    categorie: str


def creer_application(dossier=os.environ.get("BUDGET_DONNEES", ICI / "data")):
    dossier = Path(dossier)
    jeton = lire_jeton(dossier)

    def verifier(authorization: str = Header("")):
        if not secrets.compare_digest(authorization.encode(), f"Bearer {jeton}".encode()):
            raise HTTPException(401, "jeton absent ou incorrect")

    app = FastAPI(dependencies=[Depends(verifier)], docs_url=None, redoc_url=None, openapi_url=None)

    def mois_ou_dernier(mois, operations):
        return mois or max((o["mois"] for o in operations if o["date"] <= date.today().isoformat()),
                           default=date.today().isoformat()[:7])

    @app.get("/api/mois")
    def liste_des_mois():
        courant = date.today().isoformat()[:7]
        return sorted({o["mois"] for o in rapport.charger(dossier) if o["mois"] <= courant})

    @app.get("/api/resume")
    def resume(mois: str = ""):
        operations = rapport.charger(dossier)
        return rapport.resume(operations, rapport.plafonds_de(dossier),
                              mois_ou_dernier(mois, operations), date.today())

    @app.get("/api/operations")
    def operations(mois: str = ""):
        toutes = rapport.charger(dossier)
        mois = mois_ou_dernier(mois, toutes)
        return [{"date": o["date"], "commercant": commercant(o["libelle"]), "centimes": o["centimes"],
                 "categorie": o["categorie"]} for o in toutes if o["mois"] == mois]

    @app.get("/api/economies")
    def economies(mois: str = ""):
        operations = rapport.charger(dossier)
        return rapport.economies(operations, rapport.plafonds_de(dossier),
                                 mois_ou_dernier(mois, operations))

    @app.get("/api/categories")
    def categories():
        return rapport.categories(dossier)

    @app.post("/api/corrections", status_code=204)
    def corriger(correction: Correction):
        try:
            rapport.corriger(dossier, correction.commercant, correction.categorie)
        except ValueError as erreur:
            raise HTTPException(422, str(erreur))

    @app.post("/api/releves")
    def ajouter_releve(fichier: UploadFile):
        contenu = fichier.file.read(TAILLE_MAX + 1)
        if len(contenu) > TAILLE_MAX or not contenu.startswith(b"%PDF"):
            raise HTTPException(422, "un PDF de 5 Mo au plus est attendu")
        with tempfile.NamedTemporaryFile(suffix=".pdf") as temporaire:
            temporaire.write(contenu)
            temporaire.flush()
            try:
                lues, ancien, nouveau = analyser(lire_pdf(temporaire.name))
            except (subprocess.SubprocessError, ValueError):
                raise HTTPException(422, "PDF illisible")
        erreur = controler(lues, ancien, nouveau)
        if erreur:
            raise HTTPException(422, erreur)
        return {"lues": len(lues), "ajoutees": enregistrer(lues, dossier / "budget.db")}

    return app


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(creer_application(), host=os.environ.get("BUDGET_HOTE", "127.0.0.1"), port=8420)
