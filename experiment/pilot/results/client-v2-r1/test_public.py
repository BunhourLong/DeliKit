import json
import unittest
from client import fetch_all, FetchError


def page(items, next=None):
    return 200, {}, json.dumps({"items": items, "next": next})


class PublicTests(unittest.TestCase):
    def test_two_pages(self):
        pages = {"/a": page([1, 2], "/b"), "/b": page([3])}
        self.assertEqual(fetch_all(pages.__getitem__, "/a", sleep=lambda s: None), [1, 2, 3])

    def test_retry_then_success(self):
        responses = [(500, {}, ""), page(["x"])]
        slept = []
        self.assertEqual(fetch_all(lambda url: responses.pop(0), "/a", sleep=slept.append), ["x"])
        self.assertEqual(slept, [1.0])

    def test_not_found(self):
        with self.assertRaises(FetchError):
            fetch_all(lambda url: (404, {}, ""), "/a", sleep=lambda s: None)


if __name__ == "__main__":
    unittest.main()
