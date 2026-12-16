"""Test sur un relevé entièrement inventé. Lancer : python3 -m unittest"""
import tempfile
import unittest
from pathlib import Path

from importer_sg import analyser, controler, enregistrer


def ligne(gauche, montant="", fin=0):
    """Place le montant pour qu'il se termine à la colonne demandée."""
    return gauche + montant.rjust(fin - len(gauche)) if montant else gauche


DEBIT, CREDIT = 100, 125
TITRES = "    Date       Valeur      Nature".ljust(DEBIT - 5) + "Débit".ljust(25) + "Crédit"
CAFE = "01/12/2026 01/12/2026 CARTE X0000 CAFE INVENTE"
RELEVE = "\n".join([
    "12 rue Imaginaire",
    TITRES,
    ligne(" " * 60 + "SOLDE PRÉCÉDENT AU 30/11/2026", "1.000,00", CREDIT),
    ligne(CAFE, "4,50", DEBIT),
    " " * 22 + "4,50 EUR FRANCE",
    ligne(CAFE, "4,50", DEBIT),
    " " * 22 + "4,50 EUR FRANCE",
    "",
    " " * 150 + "N° INVENTE",
    "texte légal de bas de page",
    " " * 40 + "ADRESSE DU SIEGE INVENTEE",
    "\f" + " " * 30 + "NUMERO DE COMPTE INVENTE",
    TITRES,
    ligne("02/12/2026 02/12/2026 VIR RECU EMPLOYEUR FICTIF", "2 000,00", CREDIT),
    ligne(" " * 40 + "TOTAUX DES MOUVEMENTS", "9,00", DEBIT),
    ligne(" " * 40 + "NOUVEAU SOLDE AU 31/12/2026", "2.991,00", CREDIT),
])


class TestImport(unittest.TestCase):
    def test_lecture_et_controle(self):
        operations, ancien, nouveau = analyser(RELEVE)
        self.assertEqual([o["centimes"] for o in operations], [-450, -450, 200000])
        self.assertEqual((ancien, nouveau), (100000, 299100))
        self.assertTrue(operations[0]["libelle"].endswith("| 4,50 EUR FRANCE"))
        self.assertNotIn("légal", str(operations))
        self.assertNotIn("Imaginaire", str(operations))
        self.assertNotIn("SIEGE", str(operations))
        self.assertNotIn("NUMERO DE COMPTE", str(operations))
        self.assertIsNone(controler(operations, ancien, nouveau))

    def test_refus_si_une_operation_manque(self):
        operations, ancien, nouveau = analyser(RELEVE)
        self.assertIsNotNone(controler(operations[1:], ancien, nouveau))

    def test_solde_negatif_signe(self):
        releve = "\n".join([
            TITRES,
            ligne("SOLDE PRÉCÉDENT AU 01/01/2026", "1,00", CREDIT),
            ligne(CAFE, "4,50", DEBIT),
            " " * 20 + "*** SOLDE AU 30/06/2026 - 3,50 ***",
            ligne(" " * 40 + "NOUVEAU SOLDE AU 11/07/2026 -", "3,50", CREDIT),
        ])
        operations, ancien, nouveau = analyser(releve)
        self.assertEqual((ancien, nouveau), (100, -350))
        self.assertNotIn("***", operations[0]["libelle"])
        self.assertIsNone(controler(operations, ancien, nouveau))

    def test_pas_de_doublons(self):
        operations = analyser(RELEVE)[0]
        with tempfile.TemporaryDirectory() as dossier:
            base = Path(dossier) / "t.db"
            self.assertEqual(enregistrer(operations, base), 3)
            self.assertEqual(enregistrer(operations, base), 0)


if __name__ == "__main__":
    unittest.main()
