"""Données inventées. Lancer : python3 -m unittest"""
import unittest

from suivi import charger_plafonds, comparer


class TestSuivi(unittest.TestCase):
    def test_plafonds_et_depassements(self):
        plafonds = charger_plafonds("# commentaire = 1\nrevenu = 1000\ncourses = 100,50\nloisirs = 50")
        self.assertEqual(plafonds, {"revenu": 100000, "courses": 10050, "loisirs": 5000})
        self.assertEqual(comparer({"courses": 9000, "loisirs": 7000}, plafonds),
                         [("loisirs", 7000, 5000, 2000), ("courses", 9000, 10050, 0)])


if __name__ == "__main__":
    unittest.main()
