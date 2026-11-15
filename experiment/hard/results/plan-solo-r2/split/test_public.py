import unittest

from billing.report import shares_report
from billing.split import split_evenly


class PublicTests(unittest.TestCase):
    def test_split_evenly(self):
        self.assertEqual(split_evenly(100, 3), [34, 33, 33])

    def test_report(self):
        self.assertEqual(shares_report(100, ["ann", "bo", "cy"]), "ann: 0.34\nbo: 0.33\ncy: 0.33")

    def test_weighted_split(self):
        from billing.split import split
        self.assertEqual(split(100, [1, 1, 2]), [25, 25, 50])


if __name__ == "__main__":
    unittest.main()
