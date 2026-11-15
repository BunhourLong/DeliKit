import unittest

from semver import compare, satisfies


class PublicTests(unittest.TestCase):
    def test_caret(self):
        self.assertTrue(satisfies("1.4.0", "^1.2.3"))
        self.assertFalse(satisfies("2.0.0", "^1.2.3"))

    def test_comparator_set(self):
        self.assertTrue(satisfies("1.5.0", ">=1.2.3 <2.0.0"))

    def test_compare(self):
        self.assertEqual(compare("1.2.3", "1.10.0"), -1)
        self.assertEqual(compare("1.0.0", "1.0.0"), 0)


if __name__ == "__main__":
    unittest.main()
