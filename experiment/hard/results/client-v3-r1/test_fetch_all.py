import json
import unittest
from client import fetch_all, FetchError


def page(items, next=None):
    return 200, {}, json.dumps({"items": items, "next": next})


class FakeAPI:
    """Serves pages from a dict {url: (status, headers, body)} and counts requests."""

    def __init__(self, pages):
        self.pages = pages
        self.requested = []

    def get(self, url):
        self.requested.append(url)
        return self.pages[url]


class FakeQueue:
    """Serves responses in order regardless of URL; counts requests per URL."""

    def __init__(self, responses):
        self.responses = list(responses)
        self.requested = []

    def get(self, url):
        self.requested.append(url)
        return self.responses.pop(0)

    def get_raising(self, url):
        """get() that raises ConnectionError; count and fall through to responses."""
        self.requested.append(url)
        item = self.responses.pop(0)
        if isinstance(item, ConnectionError):
            raise item
        return item


class FetchAllTests(unittest.TestCase):
    def fetch(self, *args, **kwargs):
        slept = []
        result = fetch_all(*args, sleep=slept.append, **kwargs)
        return result, slept

    # ---- happy paths -----------------------------------------------------

    def test_multi_page_ordering(self):
        api = FakeAPI({"/a": page([1], "/b"), "/b": page([2, 3], "/c"), "/c": page([4])})
        result, slept = self.fetch(api.get, "/a")
        self.assertEqual(result, [1, 2, 3, 4])
        self.assertEqual(api.requested, ["/a", "/b", "/c"])
        self.assertEqual(slept, [])

    def test_empty_items(self):
        api = FakeAPI({"/a": page([])})
        result, slept = self.fetch(api.get, "/a")
        self.assertEqual(result, [])
        self.assertEqual(slept, [])

    def test_next_null_terminates(self):
        api = FakeAPI({"/a": page([1], None), "/b": page([2])})
        result, _ = self.fetch(api.get, "/a")
        self.assertEqual(result, [1])
        self.assertEqual(api.requested, ["/a"])

    def test_next_missing_terminates(self):
        api = FakeAPI({"/a": (200, {}, json.dumps({"items": [7]}))})
        result, _ = self.fetch(api.get, "/a")
        self.assertEqual(result, [7])
        self.assertEqual(api.requested, ["/a"])

    def test_next_empty_string_terminates(self):
        api = FakeAPI({"/a": page([1], "")})
        result, _ = self.fetch(api.get, "/a")
        self.assertEqual(result, [1])
        self.assertEqual(api.requested, ["/a"])

    # ---- bad 200 bodies: FetchError(200), never retried, no sleep --------

    def test_bad_body_not_valid_json(self):
        api = FakeAPI({"/a": (200, {}, "not json{")})
        with self.assertRaises(FetchError) as ctx:
            fetch_all(api.get, "/a", sleep=lambda s: self.fail("must not sleep"))
        self.assertEqual(ctx.exception.status, 200)
        self.assertEqual(api.requested, ["/a"])

    def test_bad_body_not_an_object(self):
        for body in ["[1, 2]", "5", '"str"', "true", "null"]:
            with self.subTest(body=body):
                api = FakeAPI({"/a": (200, {}, body)})
                with self.assertRaises(FetchError) as ctx:
                    fetch_all(api.get, "/a", sleep=lambda s: self.fail("must not sleep"))
                self.assertEqual(ctx.exception.status, 200)
                self.assertEqual(api.requested, ["/a"])

    def test_bad_body_no_items(self):
        api = FakeAPI({"/a": (200, {}, json.dumps({"next": None}))})
        with self.assertRaises(FetchError) as ctx:
            fetch_all(api.get, "/a", sleep=lambda s: self.fail("must not sleep"))
        self.assertEqual(ctx.exception.status, 200)
        self.assertEqual(api.requested, ["/a"])

    def test_bad_body_items_not_a_list(self):
        api = FakeAPI({"/a": (200, {}, json.dumps({"items": "x"}))})
        with self.assertRaises(FetchError) as ctx:
            fetch_all(api.get, "/a", sleep=lambda s: self.fail("must not sleep"))
        self.assertEqual(ctx.exception.status, 200)

    def test_bad_body_next_not_string_or_null(self):
        for bad in [123, True, {"deep": 1}, ["/b"]]:
            with self.subTest(next=bad):
                api = FakeAPI({"/a": (200, {}, json.dumps({"items": [], "next": bad}))})
                with self.assertRaises(FetchError) as ctx:
                    fetch_all(api.get, "/a", sleep=lambda s: self.fail("must not sleep"))
                self.assertEqual(ctx.exception.status, 200)
                self.assertEqual(api.requested, ["/a"])

    def test_bad_body_after_retry_is_not_retried(self):
        # A retryable failure followed by a 200 bad body: the bad body wins
        # with status 200 and is not retried.
        api = FakeQueue([(500, {}, ""), (200, {}, "nope")])
        result_slept = []
        with self.assertRaises(FetchError) as ctx:
            fetch_all(api.get, "/a", sleep=result_slept.append, max_retries=3)
        self.assertEqual(ctx.exception.status, 200)
        self.assertEqual(result_slept, [1.0])
        self.assertEqual(api.requested, ["/a", "/a"])

    # ---- loop detection --------------------------------------------------

    def test_loop_next_points_back_to_start(self):
        # The starting URL counts as already requested.
        api = FakeAPI({"/a": page([1], "/a")})
        with self.assertRaises(FetchError) as ctx:
            fetch_all(api.get, "/a", sleep=lambda s: self.fail("must not sleep"))
        self.assertIsNone(ctx.exception.status)
        self.assertEqual(api.requested, ["/a"])  # never requested again

    def test_loop_next_points_to_earlier_page(self):
        api = FakeAPI({"/a": page([1], "/b"), "/b": page([2], "/a")})
        with self.assertRaises(FetchError) as ctx:
            fetch_all(api.get, "/a", sleep=lambda s: self.fail("must not sleep"))
        self.assertIsNone(ctx.exception.status)
        self.assertEqual(api.requested, ["/a", "/b"])

    # ---- page limit ------------------------------------------------------

    def test_max_pages_exceeded(self):
        api = FakeAPI({"/a": page([1], "/b"), "/b": page([2])})
        with self.assertRaises(FetchError) as ctx:
            fetch_all(api.get, "/a", max_pages=1, sleep=lambda s: self.fail("must not sleep"))
        self.assertIsNone(ctx.exception.status)
        self.assertEqual(api.requested, ["/a"])  # page /b never requested

    def test_max_pages_exact_is_ok(self):
        api = FakeAPI({"/a": page([1], "/b"), "/b": page([2])})
        result, _ = self.fetch(api.get, "/a", max_pages=2)
        self.assertEqual(result, [1, 2])

    # ---- retries ---------------------------------------------------------

    def test_retry_exhaustion_500(self):
        responses = [(500, {}, "")] * 4  # max_retries=3 -> 4 attempts
        api = FakeQueue(responses)
        slept = []
        with self.assertRaises(FetchError) as ctx:
            fetch_all(api.get, "/a", sleep=slept.append, max_retries=3)
        self.assertEqual(ctx.exception.status, 500)
        self.assertEqual(api.requested, ["/a"] * 4)
        self.assertEqual(slept, [1.0, 2.0, 4.0])  # no sleep after the last attempt

    def test_retry_exhaustion_429(self):
        api = FakeQueue([(429, {}, "")] * 3)  # max_retries=2 -> 3 attempts
        slept = []
        with self.assertRaises(FetchError) as ctx:
            fetch_all(api.get, "/a", sleep=slept.append, max_retries=2, base_delay=0.5)
        self.assertEqual(ctx.exception.status, 429)
        self.assertEqual(api.requested, ["/a"] * 3)
        self.assertEqual(slept, [0.5, 1.0])

    def test_retry_exhaustion_zero_retries(self):
        api = FakeQueue([(500, {}, "")])
        slept = []
        with self.assertRaises(FetchError) as ctx:
            fetch_all(api.get, "/a", sleep=slept.append, max_retries=0)
        self.assertEqual(ctx.exception.status, 500)
        self.assertEqual(api.requested, ["/a"])
        self.assertEqual(slept, [])

    def test_every_500_to_599_is_retryable(self):
        for status in range(500, 600):
            with self.subTest(status=status):
                api = FakeQueue([(status, {}, ""), page(["x"])])
                result, slept = self.fetch(api.get, "/a")
                self.assertEqual(result, ["x"])
                self.assertEqual(slept, [1.0])
                self.assertEqual(api.requested, ["/a", "/a"])

    def test_429_is_retryable(self):
        api = FakeQueue([(429, {}, ""), page(["x"])])
        result, slept = self.fetch(api.get, "/a")
        self.assertEqual(result, ["x"])
        self.assertEqual(slept, [1.0])

    def test_connection_error_then_success(self):
        api = FakeQueue([ConnectionError(), page(["x"])])
        result, slept = self.fetch(api.get_raising, "/a")
        self.assertEqual(result, ["x"])
        self.assertEqual(slept, [1.0])
        self.assertEqual(api.requested, ["/a", "/a"])

    def test_connection_error_exhaustion_status_none(self):
        api = FakeQueue([ConnectionError()] * 3)  # max_retries=2 -> 3 attempts
        slept = []
        with self.assertRaises(FetchError) as ctx:
            fetch_all(api.get_raising, "/a", sleep=slept.append, max_retries=2)
        self.assertIsNone(ctx.exception.status)
        self.assertEqual(api.requested, ["/a"] * 3)
        self.assertEqual(slept, [1.0, 2.0])

    def test_retry_count_resets_per_page(self):
        # Each page fails twice (2 retries) then succeeds with max_retries=3.
        api = FakeQueue([
            (500, {}, ""), (503, {}, ""), page([1], "/b"),
            (502, {}, ""), (429, {}, ""), page([2]),
        ])
        result, slept = self.fetch(api.get, "/a", max_retries=3)
        self.assertEqual(result, [1, 2])
        self.assertEqual(api.requested, ["/a", "/a", "/a", "/b", "/b", "/b"])
        self.assertEqual(slept, [1.0, 2.0, 1.0, 2.0])

    def test_retry_then_success_public_shape(self):
        api = FakeQueue([(500, {}, ""), page(["x"])])
        result, slept = self.fetch(api.get, "/a")
        self.assertEqual(result, ["x"])
        self.assertEqual(slept, [1.0])

    # ---- Retry-After -----------------------------------------------------

    def test_retry_after_digits_override(self):
        api = FakeQueue([(500, {"Retry-After": "7"}, ""), page(["x"])])
        result, slept = self.fetch(api.get, "/a")
        self.assertEqual(result, ["x"])
        self.assertEqual(slept, [7])
        self.assertIsInstance(slept[0], int)

    def test_retry_after_case_insensitive_names(self):
        for headers in [{"retry-after": "3"}, {"ReTrY-aFtEr": "2"}, {"RETRY-AFTER": "9"}]:
            with self.subTest(headers=headers):
                api = FakeQueue([(500, headers, ""), page(["x"])])
                result, slept = self.fetch(api.get, "/a")
                self.assertEqual(result, ["x"])
                self.assertEqual(slept, [int(list(headers.values())[0])])

    def test_retry_after_used_per_failed_attempt(self):
        api = FakeQueue([
            (500, {"Retry-After": "5"}, ""),
            (429, {}, ""),  # no header -> normal delay for retry 2
            page(["x"]),
        ])
        result, slept = self.fetch(api.get, "/a")
        self.assertEqual(result, ["x"])
        self.assertEqual(slept, [5, 2.0])

    def test_retry_after_non_digit_values_ignored(self):
        for value in [" 7", "7 ", "+7", "", "7s", "3.5", "１２"]:
            with self.subTest(value=value):
                api = FakeQueue([(500, {"Retry-After": value}, ""), page(["x"])])
                result, slept = self.fetch(api.get, "/a")
                self.assertEqual(result, ["x"])
                self.assertEqual(slept, [1.0])  # normal delay

    def test_retry_after_ignored_even_when_connection_error_follows(self):
        # Header from a failed response applies only to that response.
        api = FakeQueue([(500, {"Retry-After": "5"}, ""), ConnectionError(), page(["x"])])
        result, slept = self.fetch(api.get_raising, "/a")
        self.assertEqual(result, ["x"])
        self.assertEqual(slept, [5, 2.0])  # retry 2 after ConnectionError: normal delay

    def test_retry_after_zero(self):
        api = FakeQueue([(500, {"Retry-After": "0"}, ""), page(["x"])])
        result, slept = self.fetch(api.get, "/a")
        self.assertEqual(result, ["x"])
        self.assertEqual(slept, [0])

    # ---- non-retryable statuses ------------------------------------------

    def test_non_retryable_status_fails_at_once(self):
        for status in [301, 400, 401, 403, 404, 410, 499, 600]:
            with self.subTest(status=status):
                api = FakeQueue([(status, {}, "")])
                slept = []
                with self.assertRaises(FetchError) as ctx:
                    fetch_all(api.get, "/a", sleep=slept.append, max_retries=3)
                self.assertEqual(ctx.exception.status, status)
                self.assertEqual(api.requested, ["/a"])
                self.assertEqual(slept, [])

    # ---- FetchError itself ------------------------------------------------

    def test_fetch_error_is_exception_with_status(self):
        self.assertTrue(issubclass(FetchError, Exception))
        error = FetchError("boom", status=404)
        self.assertEqual(error.status, 404)
        self.assertEqual(str(error), "boom")


if __name__ == "__main__":
    unittest.main()
