import unittest

from ignore import ignored


class PublicTests(unittest.TestCase):
    def test_extension_pattern(self):
        self.assertTrue(ignored(["*.log"], "server.log"))
        self.assertFalse(ignored(["*.log"], "server.txt"))

    def test_comment_and_blank_lines(self):
        self.assertFalse(ignored(["# build output", ""], "build"))

    def test_negation(self):
        self.assertFalse(ignored(["*.log", "!keep.log"], "keep.log"))


if __name__ == "__main__":
    unittest.main()
