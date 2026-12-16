"""Données inventées. Lancer : .venv/bin/python -m unittest"""
import tempfile
import unittest
from datetime import date
from pathlib import Path

from fastapi.testclient import TestClient

from importer_sg import enregistrer
from rapport import mois_suivant, rattacher, resume
from serveur import creer_application


class TestServeur(unittest.TestCase):
    def setUp(self):
        temporaire = tempfile.TemporaryDirectory()
        self.addCleanup(temporaire.cleanup)
        self.dossier = Path(temporaire.name)
        (self.dossier / "budgets.txt").write_text("revenu = 1000\ncourses = 50\n", encoding="utf-8")
        enregistrer([{"date": "2026-01-05", "valeur": "2026-01-05", "centimes": -6000,
                      "libelle": "CARTE X0000 05/01 COMMERCE INVENTE"}], self.dossier / "budget.db")
        self.client = TestClient(creer_application(self.dossier))
        jeton = (self.dossier / "jeton").read_text()
        self.entete = {"Authorization": f"Bearer {jeton}"}

    def test_liste_des_mois(self):
        self.assertEqual(self.client.get("/api/mois", headers=self.entete).json(), ["2026-01"])

    def test_categorie_ajoutee_par_les_plafonds(self):
        (self.dossier / "budgets.txt").write_text("revenu = 1\nanimaux = 20\n", encoding="utf-8")
        self.assertIn("animaux", self.client.get("/api/categories", headers=self.entete).json())

    def test_refus_sans_jeton(self):
        self.assertEqual(self.client.get("/api/resume").status_code, 401)

    def test_correction_puis_depassement(self):
        for categorie in ("loisirs et shopping", "courses"):  # le second choix remplace le premier
            reponse = self.client.post("/api/corrections", headers=self.entete,
                                       json={"commercant": "Commerce Invente", "categorie": categorie})
            self.assertEqual(reponse.status_code, 204)
        corps = self.client.get("/api/resume?mois=2026-01", headers=self.entete).json()
        self.assertEqual((corps["depense"], corps["reste"]), (6000, 94000))
        self.assertEqual(corps["categories"][0]["depassement"], 1000)

    def test_refus_de_ce_qui_n_est_pas_un_pdf(self):
        reponse = self.client.post("/api/releves", headers=self.entete,
                                   files={"fichier": ("a.pdf", b"bonjour")})
        self.assertEqual(reponse.status_code, 422)


class TestMois(unittest.TestCase):
    def test_second_virement_au_mois_suivant(self):
        import re
        regles = [("revenus", re.compile("MOTIF"))]
        ops = [{"date": d, "libelle": "MOTIF", "categorie": "revenus", "centimes": 100}
               for d in ("2026-12-01", "2026-12-30")]
        self.assertEqual([o["mois"] for o in rattacher(ops, regles)], ["2026-12", "2027-01"])
        self.assertEqual(mois_suivant("2026-09"), "2026-10")
        self.assertEqual(resume(ops, {"revenu": 100}, "2027-01", date(2027, 1, 31))["revenu_recu"], 100)


if __name__ == "__main__":
    unittest.main()
