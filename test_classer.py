"""Données entièrement inventées. Lancer : python3 -m unittest"""
import unittest

from classer import ICI, abonnements, categoriser, charger_regles, classer, commercant, virements_internes

REGLES = charger_regles([ICI / "regles.txt"])


def op(date, centimes, libelle, banque="SG"):
    return {"date": date, "centimes": centimes, "libelle": libelle, "banque": banque}


class TestClassement(unittest.TestCase):
    def test_categories(self):
        cas = {
            "CARTE X0000 01/12 UBER EATS": "restaurants et livraisons",
            "CARTE X0000 01/12 UBER TRIP": "transport",
            "CARTE X0000 01/12 UBER *EATS": "restaurants et livraisons",
            "CARTE X0000 01/12 Péage du Sud": "transport",
            "CARTE X0000 01/12 BARBIER INVENTE": "autres",
        }
        for libelle, attendu in cas.items():
            self.assertEqual(classer(libelle, -100, REGLES), attendu, libelle)
        self.assertEqual(classer("VIR RECU", 100, REGLES), "revenus")
        self.assertEqual(classer("CARTE X0000 AMAZON", 100, REGLES), "loisirs et shopping")

    def test_commercant(self):
        self.assertEqual(commercant("CARTE X0000 01/12 Magasin Fictif 42 | 4,50 EUR FRANCE"), "MAGASIN FICTIF")
        self.assertEqual(commercant("PRELEVEMENT EUROPEEN 000 | DE: Société Fictive | ID: X"), "SOCIETE FICTIVE")

        self.assertEqual(commercant("000001 VIR INSTANTANE EMIS CANAL | POUR: Personne Fictive"), "PERSONNE FICTIVE")

    def test_service_au_libelle_variable(self):
        self.assertEqual(commercant("CARTE X0000 01/12 Spotify France"), commercant("CARTE X0000 01/11 Spotify"))

    def test_virement_interne(self):
        operations = [op("2026-12-01", -5000, "VIR INSTANTANE"), op("2026-12-02", 5000, "Virement", "N26"),
                      op("2026-12-02", 5000, "VIR RECU")]
        self.assertEqual(virements_internes(operations), {0, 1})

    def test_transfert_servant_de_revenu(self):
        regles = [r for r in REGLES]
        import re
        regles.insert(0, ("revenus", re.compile("MOTIF: DECEMBRE")))
        operations = [op("2026-12-01", -5000, "VIR EMIS", "N26"), op("2026-12-01", 5000, "VIR RECU | MOTIF: decembre")]
        self.assertEqual([o["categorie"] for o in categoriser(operations, regles)], ["interne", "revenus"])

    def test_abonnement_et_hausse(self):
        operations = [op("2026-09-05", -999, "CARTE X0000 05/09 SERVICE FICTIF"),
                      op("2026-10-05", -999, "CARTE X0000 05/10 SERVICE FICTIF"),
                      op("2026-11-05", -1099, "CARTE X0000 05/11 SERVICE FICTIF"),
                      op("2026-11-06", -450, "CARTE X0000 06/11 CAFE INVENTE"),
                      op("2026-11-07", -450, "CARTE X0000 07/11 CAFE INVENTE")]
        self.assertEqual(abonnements(operations), [("SERVICE FICTIF", 1099, 100)])


if __name__ == "__main__":
    unittest.main()
