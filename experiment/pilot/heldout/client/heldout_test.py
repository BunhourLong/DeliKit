import json
import unittest
from client import fetch_all, FetchError


def page(items, next=None):
    return 200, {}, json.dumps({"items": items, "next": next})


class Api:
    """Scripted responses per URL; an exception instance is raised."""

    def __init__(self, script):
        self.script = {url: list(responses) for url, responses in script.items()}
        self.calls = []
        self.slept = []

    def get(self, url):
        self.calls.append(url)
        response = self.script[url].pop(0)
        if isinstance(response, Exception):
            raise response
        return response

    def run(self, url="/a", **kwargs):
        return fetch_all(self.get, url, sleep=self.slept.append, **kwargs)


class HeldOut(unittest.TestCase):
    def fails(self, api, status, **kwargs):
        with self.assertRaises(FetchError) as caught:
            api.run(**kwargs)
        self.assertEqual(caught.exception.status, status)
        self.assertIsInstance(caught.exception, Exception)

    def test_pages_in_order(self):
        api = Api({"/a": [page([1], "/b")], "/b": [page([], "/c")], "/c": [page([2, 3])]})
        self.assertEqual(api.run(), [1, 2, 3])
        self.assertEqual(api.calls, ["/a", "/b", "/c"])
        self.assertEqual(api.slept, [])

    def test_ways_to_end(self):
        for body in ('{"items": [1]}', '{"items": [1], "next": null}', '{"items": [1], "next": ""}'):
            with self.subTest(body=body):
                api = Api({"/a": [(200, {}, body)]})
                self.assertEqual(api.run(), [1])
                self.assertEqual(api.calls, ["/a"])

    def test_items_kept_as_is(self):
        items = [{"id": 1, "tags": ["x"]}, None, "s", 1.5, [1, 2]]
        api = Api({"/a": [page(items)]})
        self.assertEqual(api.run(), items)

    def test_backoff_sequence(self):
        api = Api({"/a": [(500, {}, ""), (503, {}, ""), (429, {}, ""), page([1])]})
        self.assertEqual(api.run(), [1])
        self.assertEqual(api.slept, [1.0, 2.0, 4.0])

    def test_base_delay(self):
        api = Api({"/a": [(500, {}, ""), (500, {}, ""), page([1])]})
        self.assertEqual(api.run(base_delay=0.5), [1])
        self.assertEqual(api.slept, [0.5, 1.0])

    def test_retries_used_up(self):
        api = Api({"/a": [(500, {}, ""), (502, {}, ""), (500, {}, ""), (503, {}, ""), page([1])]})
        self.fails(api, 503)
        self.assertEqual(len(api.calls), 4)
        self.assertEqual(api.slept, [1.0, 2.0, 4.0])

    def test_max_retries_zero(self):
        api = Api({"/a": [(500, {}, ""), page([1])]})
        self.fails(api, 500, max_retries=0)
        self.assertEqual(len(api.calls), 1)
        self.assertEqual(api.slept, [])

    def test_retry_count_restarts_per_page(self):
        api = Api({"/a": [(500, {}, ""), (500, {}, ""), page([1], "/b")],
                   "/b": [(500, {}, ""), (500, {}, ""), (500, {}, ""), page([2])]})
        self.assertEqual(api.run(), [1, 2])
        self.assertEqual(api.slept, [1.0, 2.0, 1.0, 2.0, 4.0])

    def test_retryable_status_range(self):
        for status in (429, 500, 599):
            with self.subTest(status=status):
                api = Api({"/a": [(status, {}, ""), page([1])]})
                self.assertEqual(api.run(), [1])
                self.assertEqual(api.slept, [1.0])
        for status in (400, 404, 428, 430, 499, 600, 201, 204, 301):
            with self.subTest(status=status):
                api = Api({"/a": [(status, {}, '{"items": []}'), page([1])]})
                self.fails(api, status)
                self.assertEqual(len(api.calls), 1)
                self.assertEqual(api.slept, [])

    def test_retry_after(self):
        for name in ("Retry-After", "retry-after", "RETRY-AFTER"):
            with self.subTest(name=name):
                api = Api({"/a": [(429, {name: "7"}, ""), page([1])]})
                self.assertEqual(api.run(), [1])
                self.assertEqual(api.slept, [7])
                self.assertIs(type(api.slept[0]), int)

    def test_retry_after_zero(self):
        api = Api({"/a": [(503, {"Retry-After": "0"}, ""), page([1])]})
        self.assertEqual(api.run(), [1])
        self.assertEqual(api.slept, [0])

    def test_retry_after_ignored_when_not_digits(self):
        for value in ("abc", "-1", "1.5", "+5", "٣", "1e1", "5 "):
            with self.subTest(value=value):
                api = Api({"/a": [(503, {"Retry-After": value}, ""), page([1])]})
                self.assertEqual(api.run(), [1])
                self.assertEqual(api.slept, [1.0])

    def test_retry_after_does_not_reset_backoff(self):
        api = Api({"/a": [(503, {"Retry-After": "9"}, ""), (503, {}, ""), page([1])]})
        self.assertEqual(api.run(), [1])
        self.assertEqual(api.slept, [9, 2.0])

    def test_connection_error_retried(self):
        api = Api({"/a": [ConnectionError("down"), (500, {}, ""), page([1])]})
        self.assertEqual(api.run(), [1])
        self.assertEqual(api.slept, [1.0, 2.0])

    def test_connection_error_used_up(self):
        api = Api({"/a": [(500, {}, ""), ConnectionError("down"), ConnectionError("down")]})
        self.fails(api, None, max_retries=2)
        self.assertEqual(len(api.calls), 3)
        self.assertEqual(api.slept, [1.0, 2.0])

    def test_bad_bodies_not_retried(self):
        for body in ("not json", "", "[1, 2]", '{"next": null}', '{"items": {}}',
                     '{"items": null}', '{"items": [], "next": 5}',
                     '{"items": [], "next": ["/b"]}', '"items"'):
            with self.subTest(body=body):
                api = Api({"/a": [(200, {}, body), page([1])]})
                self.fails(api, 200)
                self.assertEqual(len(api.calls), 1)
                self.assertEqual(api.slept, [])

    def test_loop(self):
        api = Api({"/a": [page([1], "/b"), page([9])], "/b": [page([2], "/a")]})
        self.fails(api, None)
        self.assertEqual(api.calls, ["/a", "/b"])

    def test_self_loop(self):
        api = Api({"/a": [page([1], "/a"), page([9])]})
        self.fails(api, None)
        self.assertEqual(api.calls, ["/a"])

    def test_page_limit(self):
        api = Api({"/a": [page([1], "/b")], "/b": [page([2], "/c")], "/c": [page([3])]})
        self.fails(api, None, max_pages=2)
        self.assertEqual(api.calls, ["/a", "/b"])

    def test_exactly_page_limit_is_fine(self):
        api = Api({"/a": [page([1], "/b")], "/b": [page([2])]})
        self.assertEqual(api.run(max_pages=2), [1, 2])
        api = Api({"/a": [page([1])]})
        self.assertEqual(api.run(max_pages=1), [1])


if __name__ == "__main__":
    unittest.main(verbosity=2)
