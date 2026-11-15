import json
import unittest
from client import fetch_all, FetchError


def page(items, next=None):
    return 200, {}, json.dumps({"items": items, "next": next})


def counted(mapping, log=None):
    """A get() over a dict of url -> response, recording requested urls."""
    def get(url):
        if log is not None:
            log.append(url)
        return mapping[url]
    return get


class ExtraTests(unittest.TestCase):
    # ---- pagination ----

    def test_order_preserved_across_pages(self):
        pages = {"/a": page([1], "/b"), "/b": page([2, 3], "/c"), "/c": page([4])}
        self.assertEqual(
            fetch_all(counted(pages), "/a", sleep=lambda s: None), [1, 2, 3, 4]
        )

    def test_ends_on_empty_string_next(self):
        pages = {"/a": page([1], "")}
        self.assertEqual(fetch_all(counted(pages), "/a", sleep=lambda s: None), [1])

    def test_ends_on_null_next(self):
        pages = {"/a": page([1], None)}
        self.assertEqual(fetch_all(counted(pages), "/a", sleep=lambda s: None), [1])

    # ---- retries ----

    def test_429_is_retryable(self):
        responses = [(429, {}, ""), page(["x"])]
        slept = []
        self.assertEqual(
            fetch_all(lambda u: responses.pop(0), "/a", sleep=slept.append), ["x"]
        )
        self.assertEqual(slept, [1.0])

    def test_retry_count_resets_per_page(self):
        # Two pages, each fails once before succeeding.
        responses = [(503, {}, ""), page([1], "/b"), (502, {}, ""), page([2])]
        slept = []
        self.assertEqual(
            fetch_all(lambda u: responses.pop(0), "/a", sleep=slept.append), [1, 2]
        )
        self.assertEqual(slept, [1.0, 1.0])

    def test_exponential_delays_no_sleep_after_last_attempt(self):
        responses = [(500, {}, "")] * 3 + [page(["x"])]
        slept = []
        result = fetch_all(
            lambda u: responses.pop(0), "/a", sleep=slept.append,
            max_retries=3, base_delay=1.0,
        )
        self.assertEqual(result, ["x"])
        self.assertEqual(slept, [1.0, 2.0, 4.0])

    def test_retries_exhausted_raises_with_last_status(self):
        calls = []

        def get(url):
            calls.append(url)
            return (503, {}, "")

        with self.assertRaises(FetchError) as ctx:
            fetch_all(get, "/a", sleep=lambda s: None, max_retries=2)
        self.assertEqual(ctx.exception.status, 503)
        self.assertEqual(len(calls), 3)  # max_retries + 1 attempts

    def test_connection_error_retried_with_normal_delay(self):
        attempts = [ConnectionError(), ConnectionError(), page(["x"])]
        slept = []

        def get(url):
            step = attempts.pop(0)
            if isinstance(step, Exception):
                raise step
            return step

        self.assertEqual(
            fetch_all(get, "/a", sleep=slept.append, max_retries=2), ["x"]
        )
        self.assertEqual(slept, [1.0, 2.0])

    def test_connection_error_exhausted_gives_status_none(self):
        def get(url):
            raise ConnectionError("boom")

        with self.assertRaises(FetchError) as ctx:
            fetch_all(get, "/a", sleep=lambda s: None, max_retries=1)
        self.assertIsNone(ctx.exception.status)

    def test_retry_after_integer_used_verbatim(self):
        responses = [(429, {"Retry-After": "7"}, ""), page(["x"])]
        slept = []
        fetch_all(lambda u: responses.pop(0), "/a", sleep=slept.append)
        self.assertEqual(slept, [7])

    def test_retry_after_header_case_insensitive(self):
        responses = [(500, {"retry-AFTER": "3"}, ""), page(["x"])]
        slept = []
        fetch_all(lambda u: responses.pop(0), "/a", sleep=slept.append)
        self.assertEqual(slept, [3])

    def test_retry_after_non_digits_ignored(self):
        for bad in ("abc", "1.5", "-3", " 5", "5 ", "１２"):
            with self.subTest(bad=bad):
                responses = [(429, {"Retry-After": bad}, ""), page(["x"])]
                slept = []
                fetch_all(lambda u: responses.pop(0), "/a", sleep=slept.append)
                self.assertEqual(slept, [1.0])

    def test_retry_after_not_present_uses_normal_delay(self):
        responses = [(429, {}, ""), page(["x"])]
        slept = []
        fetch_all(lambda u: responses.pop(0), "/a", sleep=slept.append)
        self.assertEqual(slept, [1.0])

    def test_retry_after_zero_sleeps_zero(self):
        responses = [(429, {"Retry-After": "0"}, ""), page(["x"])]
        slept = []
        fetch_all(lambda u: responses.pop(0), "/a", sleep=slept.append)
        self.assertEqual(slept, [0])

    def test_non_retryable_status_raises_at_once(self):
        calls = []
        mapping = {"/a": (404, {}, "")}
        with self.assertRaises(FetchError) as ctx:
            fetch_all(counted(mapping, calls), "/a", sleep=lambda s: None)
        self.assertEqual(ctx.exception.status, 404)
        self.assertEqual(len(calls), 1)  # no retry, no sleep

    def test_non_retryable_status_variants(self):
        for status in (201, 301, 400, 401, 403, 499, 600):
            with self.subTest(status=status):
                mapping = {"/a": (status, {}, "")}
                with self.assertRaises(FetchError) as ctx:
                    fetch_all(counted(mapping), "/a", sleep=lambda s: None)
                self.assertEqual(ctx.exception.status, status)

    # ---- bad bodies (never retried, status 200) ----

    def test_bad_bodies_raise_with_status_200_and_no_retry(self):
        cases = [
            "not json",
            "[1, 2, 3]",                          # valid JSON, not an object
            json.dumps({"next": "/b"}),           # missing "items"
            json.dumps({"items": "nope"}),        # items not a list
            json.dumps({"items": [], "next": 5}), # next neither string nor null
        ]
        for body in cases:
            with self.subTest(body=body):
                calls = []
                mapping = {"/a": (200, {}, body)}
                with self.assertRaises(FetchError) as ctx:
                    fetch_all(counted(mapping, calls), "/a", sleep=lambda s: None)
                self.assertEqual(ctx.exception.status, 200)
                self.assertEqual(len(calls), 1)

    # ---- loops and page limit ----

    def test_loop_detected_without_requesting_again(self):
        calls = []
        pages = {"/a": page([1], "/b"), "/b": page([2], "/a")}
        with self.assertRaises(FetchError) as ctx:
            fetch_all(counted(pages, calls), "/a", sleep=lambda s: None)
        self.assertIsNone(ctx.exception.status)
        self.assertEqual(calls, ["/a", "/b"])

    def test_self_loop(self):
        pages = {"/a": page([1], "/a")}
        with self.assertRaises(FetchError) as ctx:
            fetch_all(counted(pages), "/a", sleep=lambda s: None)
        self.assertIsNone(ctx.exception.status)

    def test_page_limit_raises_without_requesting_next(self):
        calls = []
        pages = {"/a": page([1], "/b"), "/b": page([2], "/c"), "/c": page([3])}
        with self.assertRaises(FetchError) as ctx:
            fetch_all(counted(pages, calls), "/a", sleep=lambda s: None, max_pages=2)
        self.assertIsNone(ctx.exception.status)
        self.assertEqual(calls, ["/a", "/b"])

    def test_exact_max_pages_with_no_next_succeeds(self):
        pages = {"/a": page([1], "/b"), "/b": page([2])}
        self.assertEqual(
            fetch_all(counted(pages), "/a", sleep=lambda s: None, max_pages=2),
            [1, 2],
        )


if __name__ == "__main__":
    unittest.main()
