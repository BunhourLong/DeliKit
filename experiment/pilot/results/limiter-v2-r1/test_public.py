import unittest
from limiter import Limiter


class PublicTests(unittest.TestCase):
    def test_limit_and_expiry(self):
        limiter = Limiter(2, 10)
        self.assertTrue(limiter.allow("a", 0))
        self.assertTrue(limiter.allow("a", 1))
        self.assertFalse(limiter.allow("a", 2))
        self.assertTrue(limiter.allow("a", 10))

    def test_keys_are_independent(self):
        limiter = Limiter(1, 10)
        self.assertTrue(limiter.allow("a", 2))
        self.assertTrue(limiter.allow("b", 1))
        self.assertFalse(limiter.allow("a", 3))


if __name__ == "__main__":
    unittest.main()
