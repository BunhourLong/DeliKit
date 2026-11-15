import json
import unittest
from client import fetch_all, FetchError


def page(items, next=None):
    return 200, {}, json.dumps({"items": items, "next": next})


class FakeGet:
    """Queue of (status, headers, body) responses per fetch."""

    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def __call__(self, url):
        self.calls.append(url)
        return self.responses.pop(0)


class ConnectionFailing:
    """get that raises ConnectionError for the first N calls, then delegates."""

    def __init__(self, failures, fallback):
        self.failures = failures
        self.fallback = fallback
        self.calls = []

    def __call__(self, url):
        self.calls.append(url)
        if self.failures > 0:
            self.failures -= 1
            raise ConnectionError("boom")
        return self.fallback(url)


class TestPages(unittest.TestCase):
    def test_single_page_no_next(self):
        get = FakeGet([page([1])])
        self.assertEqual(fetch_all(get, "/a", sleep=lambda s: None), [1])
        self.assertEqual(get.calls, ["/a"])

    def test_next_null_ends_pagination(self):
        get = FakeGet([page([1, 2], None)])
        self.assertEqual(fetch_all(get, "/a", sleep=lambda s: None), [1, 2])
        self.assertEqual(get.calls, ["/a"])

    def test_next_empty_string_ends_pagination(self):
        get = FakeGet([page([3], "")])
        self.assertEqual(fetch_all(get, "/a", sleep=lambda s: None), [3])
        self.assertEqual(get.calls, ["/a"])

    def test_order_preserved_across_pages(self):
        pages = {"/1": page([1, 2], "/2"), "/2": page([3, 4], "/3"), "/3": page([5])}
        self.assertEqual(
            fetch_all(pages.__getitem__, "/1", sleep=lambda s: None),
            [1, 2, 3, 4, 5],
        )

    def test_no_sleep_on_clean_success(self):
        slept = []
        get = FakeGet([page([1])])
        fetch_all(get, "/a", sleep=slept.append)
        self.assertEqual(slept, [])

    def test_invalid_json(self):
        get = FakeGet([(200, {}, "not json")])
        with self.assertRaises(FetchError) as ctx:
            fetch_all(get, "/a", sleep=lambda s: None)
        self.assertEqual(ctx.exception.status, 200)
        self.assertEqual(get.calls, ["/a"])  # never retried

    def test_body_not_object(self):
        get = FakeGet([(200, {}, json.dumps([1, 2]))])
        with self.assertRaises(FetchError) as ctx:
            fetch_all(get, "/a", sleep=lambda s: None)
        self.assertEqual(ctx.exception.status, 200)

    def test_missing_items(self):
        get = FakeGet([(200, {}, json.dumps({"next": None}))])
        with self.assertRaises(FetchError) as ctx:
            fetch_all(get, "/a", sleep=lambda s: None)
        self.assertEqual(ctx.exception.status, 200)

    def test_items_not_a_list(self):
        get = FakeGet([(200, {}, json.dumps({"items": "nope"}))])
        with self.assertRaises(FetchError) as ctx:
            fetch_all(get, "/a", sleep=lambda s: None)
        self.assertEqual(ctx.exception.status, 200)

    def test_next_not_string(self):
        get = FakeGet([(200, {}, json.dumps({"items": [], "next": 5}))])
        with self.assertRaises(FetchError) as ctx:
            fetch_all(get, "/a", sleep=lambda s: None)
        self.assertEqual(ctx.exception.status, 200)

    def test_pagination_loop(self):
        pages = {"/a": page([1], "/b"), "/b": page([2], "/a")}
        get = FakeGet([pages["/a"], pages["/b"]])
        with self.assertRaises(FetchError) as ctx:
            fetch_all(get, "/a", sleep=lambda s: None)
        self.assertEqual(ctx.exception.status, None)
        self.assertEqual(get.calls, ["/a", "/b"])  # repeated URL not requested

    def test_page_limit_no_extra_request(self):
        pages = {"/a": page([1], "/b"), "/b": page([2], "/c")}
        get = FakeGet([pages["/a"], pages["/b"]])
        with self.assertRaises(FetchError) as ctx:
            fetch_all(get, "/a", sleep=lambda s: None, max_pages=2)
        self.assertEqual(ctx.exception.status, None)
        self.assertEqual(get.calls, ["/a", "/b"])  # "/c" never requested


class TestRetries(unittest.TestCase):
    def test_exponential_backoff_then_success(self):
        get = FakeGet([(500, {}, ""), (429, {}, ""), page(["x"])])
        slept = []
        self.assertEqual(fetch_all(get, "/a", sleep=slept.append), ["x"])
        self.assertEqual(slept, [1.0, 2.0])

    def test_custom_base_delay(self):
        get = FakeGet([(503, {}, ""), page([])])
        slept = []
        fetch_all(get, "/a", sleep=slept.append, base_delay=0.5)
        self.assertEqual(slept, [0.5])

    def test_retries_exhausted(self):
        get = FakeGet([(503, {}, "")] * 3)
        slept = []
        with self.assertRaises(FetchError) as ctx:
            fetch_all(get, "/a", sleep=slept.append, max_retries=2)
        self.assertEqual(ctx.exception.status, 503)
        self.assertEqual(get.calls, ["/a"] * 3)  # max_retries + 1 attempts
        self.assertEqual(slept, [1.0, 2.0])  # no sleep after the last attempt

    def test_retry_count_resets_per_page(self):
        pages = {"/a": page([1], "/b"), "/b": page([2])}
        get = FakeGet([(500, {}, ""), pages["/a"], (500, {}, ""), pages["/b"]])
        slept = []
        self.assertEqual(fetch_all(get, "/a", sleep=slept.append), [1, 2])
        self.assertEqual(get.calls, ["/a", "/a", "/b", "/b"])
        self.assertEqual(slept, [1.0, 1.0])

    def test_connection_error_retried(self):
        fallback = FakeGet([page(["ok"])])
        get = ConnectionFailing(1, fallback)
        slept = []
        self.assertEqual(fetch_all(get, "/a", sleep=slept.append), ["ok"])
        self.assertEqual(slept, [1.0])

    def test_connection_error_retries_exhausted(self):
        def get(url):
            raise ConnectionError("down")

        slept = []
        with self.assertRaises(FetchError) as ctx:
            fetch_all(get, "/a", sleep=slept.append, max_retries=2)
        self.assertEqual(ctx.exception.status, None)
        self.assertEqual(slept, [1.0, 2.0])

    def test_retry_after_header_used(self):
        get = FakeGet([(429, {"Retry-After": "7"}, ""), page([])])
        slept = []
        self.assertEqual(fetch_all(get, "/a", sleep=slept.append), [])
        self.assertEqual(slept, [7])
        self.assertIsInstance(slept[0], int)

    def test_retry_after_header_case_insensitive(self):
        get = FakeGet([(500, {"retry-after": "3"}, ""), page([])])
        slept = []
        fetch_all(get, "/a", sleep=slept.append)
        self.assertEqual(slept, [3])

    def test_retry_after_invalid_value_ignored(self):
        for bad in ("abc", "1.5", "-2", "", " 4", "4s"):
            with self.subTest(value=bad):
                get = FakeGet([(429, {"Retry-After": bad}, ""), page([])])
                slept = []
                fetch_all(get, "/a", sleep=slept.append)
                self.assertEqual(slept, [1.0])

    def test_retry_after_ignored_after_connection_error(self):
        # A ConnectionError has no failed response, so the normal delay applies.
        fallback = FakeGet([page([])])
        get = ConnectionFailing(1, fallback)
        slept = []
        fetch_all(get, "/a", sleep=slept.append, base_delay=2.0)
        self.assertEqual(slept, [2.0])

    def test_unexpected_status_fails_at_once(self):
        for status in (301, 400, 403, 404):
            with self.subTest(status=status):
                get = FakeGet([(status, {}, "")])
                slept = []
                with self.assertRaises(FetchError) as ctx:
                    fetch_all(get, "/a", sleep=slept.append)
                self.assertEqual(ctx.exception.status, status)
                self.assertEqual(slept, [])
                self.assertEqual(get.calls, ["/a"])  # no retry

    def test_bad_body_after_retries_not_retried(self):
        # A retryable failure followed by a 200 with a bad body: no more retries.
        get = FakeGet([(500, {}, ""), (200, {}, "nope")])
        slept = []
        with self.assertRaises(FetchError) as ctx:
            fetch_all(get, "/a", sleep=slept.append)
        self.assertEqual(ctx.exception.status, 200)
        self.assertEqual(get.calls, ["/a", "/a"])


if __name__ == "__main__":
    unittest.main()
