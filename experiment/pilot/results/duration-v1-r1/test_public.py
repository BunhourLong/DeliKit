import unittest
from duration import parse_duration, format_duration


class PublicTests(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(parse_duration("1h30m"), 5400000)
        self.assertEqual(parse_duration("1.5h"), 5400000)

    def test_parse_invalid(self):
        with self.assertRaises(ValueError):
            parse_duration("soon")

    def test_format(self):
        self.assertEqual(format_duration(90000), "1m30s")


if __name__ == "__main__":
    unittest.main()
