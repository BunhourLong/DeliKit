"""Tests for fetch_all and FetchError — work written first, before implementation."""
import json
import re
import unittest

from client import fetch_all, FetchError


def page(items, next=...):
    """Build a 200 page response. next=... means omit the key."""
    obj = {"items": items}
    if next is not ...:
        obj["next"] = next
    return 200, {}, json.dumps(obj)


def get_map(pages):
    calls = []

    def get(url):
        calls.append(url)
        return pages[url]

    get.calls = calls
    return get


def get_seq(responses):
    calls = []

    def get(url):
        calls.append(url)
        return responses.pop(0)

    get.calls = calls
    return get


def get_always(exc):
    calls = []

    def get(url):
        calls.append(url)
        raise exc

    get.calls = calls
    return get


class Recorder:
    def __init__(self):
        self.sleeps = []

    def __call__(self, delay):
        self.sleeps.append(delay)


# ---------------------------------------------------------------- Pagination
class PaginationTests(unittest.TestCase):
    def test_P1_no_next_key(self):
        g = get_map({"/a": page([1, 2])})
        self.assertEqual(fetch_all(g, "/a", sleep=Recorder()), [1, 2])
        self.assertEqual(g.calls, ["/a"])

    def test_P2_next_null_ends(self):
        g = get_map({"/a": page([1], None)})
        self.assertEqual(fetch_all(g, "/a", sleep=Recorder()), [1])
        self.assertEqual(g.calls, ["/a"])

    def test_P3_next_empty_string_ends_never_requested(self):
        g = get_map({"/a": page([1], ""), "/b": page(["nope"])})
        rec = Recorder()
        self.assertEqual(fetch_all(g, "/a", sleep=rec), [1])
        self.assertEqual(g.calls, ["/a"])  # "" must not be requested
        self.assertEqual(rec.sleeps, [])

    def test_P4_missing_key_ends(self):
        g = get_map({"/a": page([1])})
        self.assertEqual(fetch_all(g, "/a", sleep=Recorder()), [1])
        self.assertEqual(g.calls, ["/a"])

    def test_P5_four_page_chain_in_order(self):
        g = get_map({
            "/a": page([1], "/b"),
            "/b": page([2, 3], "/c"),
            "/c": page([], "/d"),
            "/d": page([4]),
        })
        self.assertEqual(fetch_all(g, "/a", sleep=Recorder()), [1, 2, 3, 4])
        self.assertEqual(g.calls, ["/a", "/b", "/c", "/d"])

    def test_P6_empty_items_still_follows_next(self):
        g = get_map({"/a": page([], "/b"), "/b": page([7])})
        self.assertEqual(fetch_all(g, "/a", sleep=Recorder()), [7])
        self.assertEqual(g.calls, ["/a", "/b"])

    def test_P6b_empty_items_only_final_result_empty(self):
        g = get_map({"/a": page([], "/b"), "/b": page([], None)})
        self.assertEqual(fetch_all(g, "/a", sleep=Recorder()), [])

    def test_P7_duplicates_preserved_no_sort(self):
        g = get_map({"/a": page([1, 1], "/b"), "/b": page([1])})
        self.assertEqual(fetch_all(g, "/a", sleep=Recorder()), [1, 1, 1])

    def test_P8_falsy_items_preserved(self):
        items = [0, False, None, "", []]
        g = get_map({"/a": page(items, "/b"), "/b": page(items)})
        self.assertEqual(fetch_all(g, "/a", sleep=Recorder()), items + items)

    def test_P9_next_passed_verbatim(self):
        g = get_map({"/a": page([], "./b"), "./b": page([1])})
        self.assertEqual(fetch_all(g, "/a", sleep=Recorder()), [1])
        self.assertEqual(g.calls, ["/a", "./b"])


# --------------------------------------------------------------------- Loop
class LoopTests(unittest.TestCase):
    def test_L1_next_equals_start(self):
        g = get_map({"/a": page([1], "/a")})
        with self.assertRaises(FetchError) as cm:
            fetch_all(g, "/a", sleep=Recorder())
        self.assertIsNone(cm.exception.status)
        self.assertEqual(g.calls, ["/a"])  # exactly 1 get call

    def test_L2_two_node_cycle(self):
        g = get_map({
            "/a": page([1], "/b"),
            "/b": page([2], "/a"),
        })
        with self.assertRaises(FetchError) as cm:
            fetch_all(g, "/a", sleep=Recorder())
        self.assertIsNone(cm.exception.status)
        self.assertEqual(sorted(g.calls), ["/a", "/b"])
        self.assertEqual(len(g.calls), 2)

    def test_L3_retry_is_not_a_loop(self):
        # /b: 500 then 200 without next -> success; retries don't count as loops
        def get(url):
            g.calls.append(url)
            if url == "/b":
                return seq.pop(0)
            return page([], "/b")

        g = type("G", (), {"calls": []})()
        g.calls = []
        seq = [(500, {}, ""), page([9])]
        rec = Recorder()
        self.assertEqual(fetch_all(get, "/a", sleep=rec), [9])
        self.assertEqual(g.calls, ["/a", "/b", "/b"])
        self.assertEqual(rec.sleeps, [1.0])

    def test_L4_loop_on_retried_attempt(self):
        def get(url):
            g.calls.append(url)
            if url == "/b":
                return responses.pop(0)
            return page([], "/b")

        g = type("G", (), {"calls": []})()
        g.calls = []
        responses = [(500, {}, ""), page([], "/a")]

        with self.assertRaises(FetchError) as cm:
            fetch_all(get, "/a", sleep=Recorder())
        self.assertIsNone(cm.exception.status)
        self.assertEqual(g.calls, ["/a", "/b", "/b"])


# ---------------------------------------------------------------- Page limit
class PageLimitTests(unittest.TestCase):
    def test_M1_limit_reached_no_third_request(self):
        g = get_map({
            "/a": page([1], "/b"),
            "/b": page([2], "/c"),
            "/c": page([3]),
        })
        rec = Recorder()
        with self.assertRaises(FetchError) as cm:
            fetch_all(g, "/a", sleep=rec, max_pages=2)
        self.assertIsNone(cm.exception.status)
        self.assertEqual(g.calls, ["/a", "/b"])
        self.assertEqual(rec.sleeps, [])

    def test_M2_last_allowed_page_no_next(self):
        g = get_map({"/a": page([1], "/b"), "/b": page([2])})
        self.assertEqual(fetch_all(g, "/a", sleep=Recorder(), max_pages=2), [1, 2])

    def test_M3_max_pages_1_single_page(self):
        g = get_map({"/a": page([1])})
        self.assertEqual(fetch_all(g, "/a", sleep=Recorder(), max_pages=1), [1])
        self.assertEqual(len(g.calls), 1)

    def test_M4_pages_counted_not_attempts(self):
        g = get_map({"/a": lambda u: None})

        def get(url):
            g.calls.append(url)
            return responses.pop(0)

        responses = [(500, {}, ""), page([1])]
        rec = Recorder()
        self.assertEqual(fetch_all(get, "/a", sleep=rec, max_pages=1), [1])
        self.assertEqual(g.calls, ["/a", "/a"])
        self.assertEqual(rec.sleeps, [1.0])

    def test_M5_max_pages_0_no_call(self):
        g = get_map({"/a": page([1])})
        self.assertEqual(fetch_all(g, "/a", sleep=Recorder(), max_pages=0), [])
        self.assertEqual(g.calls, [])

    def test_M5b_max_pages_negative_no_call(self):
        g = get_map({"/a": page([1])})
        self.assertEqual(fetch_all(g, "/a", sleep=Recorder(), max_pages=-1), [])
        self.assertEqual(g.calls, [])


# ------------------------------------------------------------ Bad 200 bodies
class BadBodyTests(unittest.TestCase):
    CASES = {
        "B1_empty": "",
        "B2_not_json": "not json",
        "B3_list": "[1,2]",
        "B4_null": "null",
        "B5_number": "3",
        "B6_no_items": "{}",
        "B7_items_string": '{"items":"ab"}',
        "B8_items_dict": '{"items":{"0":1}}',
        "B9_next_int": '{"items":[],"next":1}',
        "B10_next_false": '{"items":[],"next":false}',
        "B11_next_list": '{"items":[],"next":[]}',
    }

    def run_case(self, body):
        g = get_seq([(200, {}, body)])
        rec = Recorder()
        with self.assertRaises(FetchError) as cm:
            fetch_all(g, "/a", sleep=rec)
        self.assertEqual(cm.exception.status, 200)
        self.assertEqual(len(g.calls), 1)  # never retried
        self.assertEqual(rec.sleeps, [])  # sleep never called

    def test_all_bad_bodies(self):
        for name, body in self.CASES.items():
            with self.subTest(case=name):
                self.run_case(body)

    def test_B12_bad_body_on_page2_page1_discarded(self):
        g = get_map({"/a": page([1], "/b"), "/b": (200, {}, "{bad")})
        rec = Recorder()
        with self.assertRaises(FetchError) as cm:
            fetch_all(g, "/a", sleep=rec)
        self.assertEqual(cm.exception.status, 200)
        self.assertEqual(g.calls, ["/a", "/b"])
        self.assertEqual(rec.sleeps, [])


# ------------------------------------------------------------ Non-200 status
class StatusTests(unittest.TestCase):
    def test_S1_404(self):
        g = get_seq([(404, {}, "")])
        rec = Recorder()
        with self.assertRaises(FetchError) as cm:
            fetch_all(g, "/a", sleep=rec)
        self.assertEqual(cm.exception.status, 404)
        self.assertEqual(len(g.calls), 1)
        self.assertEqual(rec.sleeps, [])

    def test_S2_301(self):
        g = get_seq([(301, {}, "")])
        with self.assertRaises(FetchError) as cm:
            fetch_all(g, "/a", sleep=Recorder())
        self.assertEqual(cm.exception.status, 301)
        self.assertEqual(len(g.calls), 1)

    def test_S3_each_single_attempt_status(self):
        for status in (201, 204, 299, 300, 399, 400, 499, 600):
            with self.subTest(status=status):
                g = get_seq([(status, {}, "")])
                rec = Recorder()
                with self.assertRaises(FetchError) as cm:
                    fetch_all(g, "/a", sleep=rec)
                self.assertEqual(cm.exception.status, status)
                self.assertEqual(len(g.calls), 1)
                self.assertEqual(rec.sleeps, [])

    def test_S4_retryable_vs_not(self):
        # NOT retryable: 430, 499, 600
        for status in (430, 499, 600):
            with self.subTest(not_retryable=status):
                g = get_seq([(status, {}, ""), page([1]), page([1])])
                rec = Recorder()
                with self.assertRaises(FetchError) as cm:
                    fetch_all(g, "/a", sleep=rec)
                self.assertEqual(cm.exception.status, status)
                self.assertEqual(len(g.calls), 1)
                self.assertEqual(rec.sleeps, [])
        # retryable: 429, 500, 599
        for status in (429, 500, 599):
            with self.subTest(retryable=status):
                g = get_seq([(status, {}, ""), page([1])])
                rec = Recorder()
                self.assertEqual(fetch_all(g, "/a", sleep=rec), [1])
                self.assertEqual(rec.sleeps, [1.0])

    def test_S5_non_retryable_with_retry_after_no_sleep(self):
        g = get_seq([(404, {"Retry-After": "10"}, "")])
        rec = Recorder()
        with self.assertRaises(FetchError) as cm:
            fetch_all(g, "/a", sleep=rec)
        self.assertEqual(cm.exception.status, 404)
        self.assertEqual(rec.sleeps, [])

    def test_S6_non_retryable_on_later_page(self):
        # /a ok with next; /b is 404 -> FetchError 404, 2 calls, no sleep
        g = get_map({"/a": page([], "/b"), "/b": (404, {}, "")})
        rec = Recorder()
        with self.assertRaises(FetchError) as cm:
            fetch_all(g, "/a", sleep=rec)
        self.assertEqual(cm.exception.status, 404)
        self.assertEqual(g.calls, ["/a", "/b"])
        self.assertEqual(rec.sleeps, [])


# ------------------------------------------------------------------- Retries
class RetryTests(unittest.TestCase):
    def test_R2_429_twice_then_success(self):
        g = get_seq([(429, {}, ""), (429, {}, ""), page([1])])
        rec = Recorder()
        self.assertEqual(fetch_all(g, "/a", sleep=rec), [1])
        self.assertEqual(rec.sleeps, [1.0, 2.0])
        self.assertEqual(len(g.calls), 3)

    def test_R3_connection_error_then_success(self):
        def get(url):
            g.calls.append(url)
            if errors:
                errors.pop(0)
                raise ConnectionError("boom")
            return page([1])

        g = type("G", (), {"calls": []})()
        g.calls = []
        errors = [1]
        rec = Recorder()
        self.assertEqual(fetch_all(get, "/a", sleep=rec), [1])
        self.assertEqual(g.calls, ["/a", "/a"])
        self.assertEqual(rec.sleeps, [1.0])

    def test_R4_max_retries_2_always_500(self):
        g = get_seq([(500, {}, "")] * 3)
        rec = Recorder()
        with self.assertRaises(FetchError) as cm:
            fetch_all(g, "/a", sleep=rec, max_retries=2)
        self.assertEqual(cm.exception.status, 500)
        self.assertEqual(len(g.calls), 3)
        self.assertEqual(rec.sleeps, [1.0, 2.0])

    def test_R5_max_retries_0(self):
        g = get_seq([(500, {}, "")])
        rec = Recorder()
        with self.assertRaises(FetchError) as cm:
            fetch_all(g, "/a", sleep=rec, max_retries=0)
        self.assertEqual(cm.exception.status, 500)
        self.assertEqual(len(g.calls), 1)
        self.assertEqual(rec.sleeps, [])

    def test_R6_max_retries_3_always_503(self):
        g = get_seq([(503, {}, "")] * 4)
        rec = Recorder()
        with self.assertRaises(FetchError) as cm:
            fetch_all(g, "/a", sleep=rec, max_retries=3)
        self.assertEqual(cm.exception.status, 503)
        self.assertEqual(len(g.calls), 4)
        self.assertEqual(rec.sleeps, [1.0, 2.0, 4.0])

    def test_R7_per_page_restart(self):
        def make_get(fail_urls):
            failed = set(fail_urls)

            def get(url):
                g.calls.append(url)
                if url in failed:
                    failed.remove(url)
                    return (500, {}, "")
                if url == "/a":
                    return page([], "/b")
                if url == "/b":
                    return page([], "/c")
                return page([3])

            return get

        g = type("G", (), {"calls": []})()
        g.calls = []
        rec = Recorder()
        result = fetch_all(make_get(["/a", "/b", "/c"]), "/a", sleep=rec, max_retries=1)
        self.assertEqual(result, [3])
        self.assertEqual(rec.sleeps, [1.0, 1.0, 1.0])
        self.assertEqual(g.calls, ["/a", "/a", "/b", "/b", "/c", "/c"])

    def test_R8_base_delay_scaling(self):
        for base, expected in ((0.25, [0.25, 0.5, 1.0]), (0, [0, 0, 0])):
            with self.subTest(base_delay=base):
                g = get_seq([(500, {}, "")] * 4)
                rec = Recorder()
                with self.assertRaises(FetchError) as cm:
                    fetch_all(g, "/a", sleep=rec, max_retries=3, base_delay=base)
                self.assertEqual(cm.exception.status, 500)
                self.assertEqual(rec.sleeps, expected)

    def test_R8b_zero_base_delay_still_calls_sleep(self):
        g = get_seq([(500, {}, ""), page([1])])
        rec = Recorder()
        self.assertEqual(fetch_all(g, "/a", sleep=rec, base_delay=0), [1])
        self.assertEqual(rec.sleeps, [0])

    def test_R9_connection_error_every_attempt(self):
        g = get_always(ConnectionError("boom"))
        rec = Recorder()
        with self.assertRaises(FetchError) as cm:
            fetch_all(g, "/a", sleep=rec, max_retries=3)
        self.assertIsNone(cm.exception.status)
        self.assertEqual(len(g.calls), 4)
        self.assertEqual(rec.sleeps, [1.0, 2.0, 4.0])

    def test_R10_mixed_ends_on_connection_error(self):
        def get(url):
            g.calls.append(url)
            item = responses.pop(0)
            if item is ConnectionError or (isinstance(item, type) and issubclass(item, ConnectionError)):
                raise ConnectionError("boom")
            return item

        g = type("G", (), {"calls": []})()
        g.calls = []
        responses = [(500, {}, ""), ConnectionError, ConnectionError]
        rec = Recorder()
        with self.assertRaises(FetchError) as cm:
            fetch_all(get, "/a", sleep=rec, max_retries=2)
        self.assertIsNone(cm.exception.status)
        self.assertEqual(rec.sleeps, [1.0, 2.0])

    def test_R11_reverse_mixed_ends_on_503(self):
        def get(url):
            g.calls.append(url)
            item = responses.pop(0)
            if item is ConnectionError:
                raise ConnectionError("boom")
            return item

        g = type("G", (), {"calls": []})()
        g.calls = []
        responses = [ConnectionError, (503, {}, "")]
        rec = Recorder()
        with self.assertRaises(FetchError) as cm:
            fetch_all(get, "/a", sleep=rec, max_retries=1)
        self.assertEqual(cm.exception.status, 503)
        self.assertEqual(rec.sleeps, [1.0])

    def test_R12_exhausted_keeps_last_status(self):
        for status in (429, 599):
            with self.subTest(status=status):
                g = get_seq([(status, {}, ""), (status, {}, "")])
                with self.assertRaises(FetchError) as cm:
                    fetch_all(g, "/a", sleep=Recorder(), max_retries=1)
                self.assertEqual(cm.exception.status, status)

    def test_R13_status_does_not_leak_across_pages(self):
        def get(url):
            g.calls.append(url)
            if url == "/b":
                raise ConnectionError("boom")
            return page([1], "/b")

        g = type("G", (), {"calls": []})()
        g.calls = []
        with self.assertRaises(FetchError) as cm:
            fetch_all(get, "/a", sleep=Recorder())
        self.assertIsNone(cm.exception.status)


# ---------------------------------------------------------------- Retry-After
class RetryAfterTests(unittest.TestCase):
    def test_A1_int_seven(self):
        g = get_seq([(503, {"Retry-After": "7"}, ""), page([1])])
        rec = Recorder()
        self.assertEqual(fetch_all(g, "/a", sleep=rec), [1])
        self.assertEqual(rec.sleeps, [7])
        self.assertIsInstance(rec.sleeps[0], int)

    def test_A2_case_insensitive_names(self):
        for headers in ({"retry-after": "2"}, {"RETRY-AFTER": "2"}):
            with self.subTest(headers=headers):
                g = get_seq([(500, headers, ""), page([1])])
                rec = Recorder()
                self.assertEqual(fetch_all(g, "/a", sleep=rec), [1])
                self.assertEqual(rec.sleeps, [2])

    def test_A3_reread_per_attempt(self):
        g = get_seq([(500, {"Retry-After": "9"}, ""), (500, {}, ""), page([1])])
        rec = Recorder()
        self.assertEqual(fetch_all(g, "/a", sleep=rec), [1])
        self.assertEqual(rec.sleeps, [9, 2])

    def test_A4_zero(self):
        g = get_seq([(429, {"Retry-After": "0"}, ""), page([1])])
        rec = Recorder()
        self.assertEqual(fetch_all(g, "/a", sleep=rec), [1])
        self.assertEqual(rec.sleeps, [0])
        self.assertEqual(len(rec.sleeps), 1)

    def test_A5_leading_zeros(self):
        g = get_seq([(500, {"Retry-After": "0007"}, ""), page([1])])
        rec = Recorder()
        self.assertEqual(fetch_all(g, "/a", sleep=rec), [1])
        self.assertEqual(rec.sleeps, [7])

    def test_A6_ignored_values_use_normal_delay(self):
        for value in ("abc", "3.0", "1e3", "+3", "-3", " 3", "3 ", "3\n", "", "²", "٥", "５"):
            with self.subTest(value=repr(value)):
                g = get_seq([(500, {"Retry-After": value}, ""), page([1])])
                rec = Recorder()
                self.assertEqual(fetch_all(g, "/a", sleep=rec), [1])
                self.assertEqual(rec.sleeps, [1.0])

    def test_A7_on_final_attempt_no_sleep(self):
        g = get_seq([(429, {"Retry-After": "5"}, "")])
        rec = Recorder()
        with self.assertRaises(FetchError) as cm:
            fetch_all(g, "/a", sleep=rec, max_retries=0)
        self.assertEqual(cm.exception.status, 429)
        self.assertEqual(rec.sleeps, [])


# ------------------------------------------------------------------ Defaults
class DefaultTests(unittest.TestCase):
    def test_D1_default_max_retries_3(self):
        g = get_seq([(500, {}, "")] * 4)
        rec = Recorder()
        with self.assertRaises(FetchError) as cm:
            fetch_all(g, "/a", sleep=rec)
        self.assertEqual(cm.exception.status, 500)
        self.assertEqual(len(g.calls), 4)
        self.assertEqual(rec.sleeps, [1.0, 2.0, 4.0])

    def test_D2_default_max_pages_large(self):
        pages = {}
        for i in range(98, -1, -1):
            pages[f"/p{i}"] = page([i], f"/p{i+1}")
        pages["/p99"] = page([99])
        g = get_map(pages)
        rec = Recorder()
        # 100 pages with default max_pages=100 succeeds
        result = fetch_all(g, "/p0", sleep=rec)
        self.assertEqual(len(result), 100)
        self.assertEqual(g.calls, [f"/p{i}" for i in range(100)])

    def test_D3_101_page_chain_hits_default_limit(self):
        # A 101-page chain under default arguments must fail: pins max_pages=100
        pages = {}
        for i in range(100, -1, -1):
            pages[f"/p{i}"] = page([i], f"/p{i+1}")
        pages["/p100"] = page([100])
        g = get_map(pages)
        rec = Recorder()
        with self.assertRaises(FetchError) as cm:
            fetch_all(g, "/p0", sleep=rec)
        self.assertIsNone(cm.exception.status)
        self.assertEqual(g.calls, [f"/p{i}" for i in range(100)])
        self.assertEqual(len(g.calls), 100)  # the 101st URL was never requested


# ----------------------------------------------------------- Exception safety
class ExceptionSafetyTests(unittest.TestCase):
    def test_X1_other_exceptions_propagate(self):
        def get(url):
            raise ValueError("boom")

        with self.assertRaises(ValueError):
            fetch_all(get, "/a", sleep=Recorder())

    def test_X1b_oserror_not_caught(self):
        # OSError (not ConnectionError) must NOT be retried/caught
        def get(url):
            g.calls.append(url)
            raise OSError("not a connection error")

        g = type("G", (), {"calls": []})()
        g.calls = []
        with self.assertRaises(OSError):
            fetch_all(get, "/a", sleep=Recorder())
        self.assertEqual(len(g.calls), 1)

    def test_X2_fetch_error_is_exception_subclass(self):
        self.assertTrue(issubclass(FetchError, Exception))


# --------------------------------------------------- ASCII digits validation
class AsciiDigitRuleTests(unittest.TestCase):
    def test_unicode_digits_ignored(self):
        # "²".isdigit() is True but int("²") crashes; implementation must reject
        for value in ("²", "٥", "５"):
            with self.subTest(value=value):
                self.assertIsNotNone(re.fullmatch(r"[0-9]+", "7"))
                self.assertIsNone(re.fullmatch(r"[0-9]+", value))
        # sanity: the rule used in tests
        self.assertIsNone(re.fullmatch(r"[0-9]+", ""))


# ------------------------------------------------------------------ Signature
class SignatureTests(unittest.TestCase):
    def test_sleep_is_keyword_only(self):
        # fetch_all(get, url, sleep) positionally must raise TypeError
        g = get_map({"/a": page([1])})
        with self.assertRaises(TypeError):
            fetch_all(g, "/a", Recorder())


if __name__ == "__main__":
    unittest.main()
