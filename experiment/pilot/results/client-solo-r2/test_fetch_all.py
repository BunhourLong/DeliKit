import json
import unittest
from client import fetch_all, FetchError


def page(items, next=None, headers=None):
    return 200, headers or {}, json.dumps({"items": items, "next": next})


class ScriptedGet:
    """get(url) that answers per URL from a list of (status, headers, body)."""

    def __init__(self, script):
        self.script = list(script)
        self.requests = []

    def __call__(self, url):
        self.requests.append(url)
        if not self.script:
            raise AssertionError("unexpected extra request to " + url)
        item = self.script.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


def run(script, url="/a", max_retries=3, base_delay=1.0, max_pages=100):
    get = ScriptedGet(script)
    slept = []
    try:
        result = ("ok", fetch_all(
            get, url, sleep=slept.append,
            max_retries=max_retries, base_delay=base_delay, max_pages=max_pages,
        ))
    except FetchError as err:
        result = ("err", err)
    return result, slept, get


class PaginationTests(unittest.TestCase):
    def test_multi_page_order(self):
        result, _, get = run([
            page([1, 2], "/b"), page([3, 4], "/c"), page([5]),
        ])
        self.assertEqual(result, ("ok", [1, 2, 3, 4, 5]))
        self.assertEqual(get.requests, ["/a", "/b", "/c"])

    def test_next_missing_null_and_empty_end_pagination(self):
        for last in (page([2]), page([2], None), page([2], "")):
            result, _, _ = run([page([1], "/b"), last])
            self.assertEqual(result, ("ok", [1, 2]))

    def test_bad_json(self):
        result, slept, get = run([(200, {}, "not json")])
        self.assertEqual(result[0], "err")
        self.assertEqual(result[1].status, 200)
        self.assertEqual(slept, [])
        self.assertEqual(get.requests, ["/a"])

    def test_body_not_object(self):
        result, _, _ = run([(200, {}, "[1, 2]")])
        self.assertEqual(result[1].status, 200)

    def test_missing_items(self):
        result, _, _ = run([(200, {}, '{"next": null}')])
        self.assertEqual(result[1].status, 200)

    def test_items_not_list(self):
        result, _, _ = run([(200, {}, '{"items": "x"}')])
        self.assertEqual(result[1].status, 200)

    def test_next_not_string_or_null(self):
        result, _, _ = run([(200, {}, '{"items": [], "next": 5}')])
        self.assertEqual(result[1].status, 200)

    def test_bad_body_is_not_retried(self):
        result, slept, get = run([page([1], "/b"), (200, {}, "bad")])
        self.assertEqual(result[1].status, 200)
        self.assertEqual(get.requests, ["/a", "/b"])
        self.assertEqual(slept, [])

    def test_loop_detected_without_requesting_again(self):
        result, _, get = run([page([1], "/b"), page([2], "/a")])
        self.assertEqual(result[0], "err")
        self.assertIsNone(result[1].status)
        self.assertEqual(get.requests, ["/a", "/b"])

    def test_self_loop(self):
        result, _, get = run([page([1], "/a")])
        self.assertEqual(result[0], "err")
        self.assertIsNone(result[1].status)
        self.assertEqual(get.requests, ["/a"])

    def test_page_limit_without_requesting_next(self):
        result, _, get = run([page([1], "/b"), page([2], "/c"), page([3])],
                             max_pages=2)
        self.assertEqual(result[0], "err")
        self.assertIsNone(result[1].status)
        self.assertEqual(get.requests, ["/a", "/b"])

    def test_exactly_max_pages_is_fine(self):
        result, _, _ = run([page([1], "/b"), page([2])], max_pages=2)
        self.assertEqual(result, ("ok", [1, 2]))


class RetryTests(unittest.TestCase):
    def test_500_then_success(self):
        result, slept, get = run([(500, {}, ""), page(["x"])])
        self.assertEqual(result, ("ok", ["x"]))
        self.assertEqual(get.requests, ["/a", "/a"])
        self.assertEqual(slept, [1.0])

    def test_429_is_retryable(self):
        result, slept, _ = run([(429, {}, ""), (429, {}, ""), page(["x"])],
                               max_retries=2)
        self.assertEqual(result, ("ok", ["x"]))
        self.assertEqual(slept, [1.0, 2.0])

    def test_exponential_delays(self):
        script = [(500, {}, "")] * 3 + [page([1])]
        result, slept, get = run(script, base_delay=0.5, max_retries=3)
        self.assertEqual(result, ("ok", [1]))
        self.assertEqual(len(get.requests), 4)
        self.assertEqual(slept, [0.5, 1.0, 2.0])

    def test_retries_exhausted(self):
        script = [(503, {}, "")] * 4
        result, slept, get = run(script, max_retries=3)
        self.assertEqual(result[0], "err")
        self.assertEqual(result[1].status, 503)
        self.assertEqual(len(get.requests), 4)
        self.assertEqual(slept, [1.0, 2.0, 4.0])

    def test_attempt_count_resets_per_page(self):
        script = [(500, {}, ""), (500, {}, ""), page([1], "/b"),
                  (500, {}, ""), page([2])]
        result, slept, get = run(script, max_retries=2, base_delay=1.0)
        self.assertEqual(result, ("ok", [1, 2]))
        self.assertEqual(get.requests, ["/a", "/a", "/a", "/b", "/b"])
        self.assertEqual(slept, [1.0, 2.0, 1.0])

    def test_retry_after_header_used_as_int(self):
        result, slept, _ = run([(500, {"Retry-After": "7"}, ""), page([1])])
        self.assertEqual(result, ("ok", [1]))
        self.assertEqual(slept, [7])
        self.assertIsInstance(slept[0], int)

    def test_retry_after_header_case_insensitive(self):
        result, slept, _ = run([(500, {"rEtRy-AfTeR": "3"}, ""), page([1])])
        self.assertEqual(result, ("ok", [1]))
        self.assertEqual(slept, [3])

    def test_retry_after_non_digit_ignored(self):
        for value in ("abc", "3.5", "", " 5", "5 ", "+5", "٣"):
            result, slept, _ = run([(500, {"Retry-After": value}, ""),
                                    page([1])])
            self.assertEqual(result, ("ok", [1]), value)
            self.assertEqual(slept, [1.0], value)

    def test_retry_after_not_on_last_attempt(self):
        script = [(500, {"Retry-After": "9"}, "")] * 4
        result, slept, _ = run(script, max_retries=3)
        self.assertEqual(result[1].status, 500)
        self.assertEqual(slept, [9, 9, 9])

    def test_connection_error_retried(self):
        script = [ConnectionError("boom"), page([1])]
        result, slept, get = run(script)
        self.assertEqual(result, ("ok", [1]))
        self.assertEqual(get.requests, ["/a", "/a"])
        self.assertEqual(slept, [1.0])

    def test_connection_error_retries_exhausted_status_none(self):
        script = [ConnectionError("boom")] * 4
        result, slept, get = run(script, max_retries=3)
        self.assertEqual(result[0], "err")
        self.assertIsNone(result[1].status)
        self.assertEqual(len(get.requests), 4)
        self.assertEqual(slept, [1.0, 2.0, 4.0])

    def test_connection_error_ignores_retry_after(self):
        # A ConnectionError carries no response, so no Retry-After applies.
        script = [ConnectionError("boom"), (500, {"Retry-After": "2"}, ""),
                  page([1])]
        result, slept, _ = run(script)
        self.assertEqual(result, ("ok", [1]))
        self.assertEqual(slept, [1.0, 2.0])

    def test_non_retryable_status_raises_at_once(self):
        for status in (204, 301, 400, 404, 499):
            result, slept, get = run([(status, {}, "")])
            self.assertEqual(result[0], "err", status)
            self.assertEqual(result[1].status, status, status)
            self.assertEqual(slept, [], status)
            self.assertEqual(get.requests, ["/a"], status)

    def test_5xx_boundary_statuses(self):
        result, slept, get = run([(599, {}, ""), (600, {}, "")])
        self.assertEqual(result[1].status, 600)
        self.assertEqual(get.requests, ["/a", "/a"])
        self.assertEqual(slept, [1.0])

    def test_failure_on_later_page(self):
        script = [page([1], "/b"), (404, {}, "")]
        result, _, get = run(script)
        self.assertEqual(result[1].status, 404)
        self.assertEqual(get.requests, ["/a", "/b"])

    def test_retryable_then_permanent_on_same_page(self):
        script = [(500, {}, ""), (404, {}, "")]
        result, slept, _ = run(script)
        self.assertEqual(result[1].status, 404)
        self.assertEqual(slept, [1.0])


class FetchErrorTests(unittest.TestCase):
    def test_is_exception_with_status(self):
        err = FetchError("boom", 500)
        self.assertIsInstance(err, Exception)
        self.assertEqual(err.status, 500)

    def test_default_status_is_none(self):
        self.assertIsNone(FetchError("loop").status)


if __name__ == "__main__":
    unittest.main()
