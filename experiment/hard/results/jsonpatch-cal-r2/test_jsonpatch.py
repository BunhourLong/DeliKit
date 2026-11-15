"""Tests for jsonpatch: RFC 6902 behaviour, RFC 6901 pointers, errors."""

import copy
import unittest

from jsonpatch import PatchError, apply_patch


def raised(doc, patch):
    """Assert apply_patch raises PatchError and returns the message."""
    try:
        apply_patch(doc, patch)
    except PatchError as exc:
        return str(exc)
    raise AssertionError("expected PatchError for %r" % (patch,))


class AppendixExamples(unittest.TestCase):
    """RFC 6902 Appendix A examples."""

    def test_a1_adding_object_member(self):
        self.assertEqual(
            apply_patch(
                {"foo": "bar", "baz": [1, 2, 3]},
                [{"op": "add", "path": "/baz", "value": "qux"}],
            ),
            {"foo": "bar", "baz": "qux"},
        )
        self.assertEqual(
            apply_patch(
                {"foo": ["bar", "baz"]},
                [{"op": "add", "path": "/foo/1", "value": "qux"}],
            ),
            {"foo": ["bar", "qux", "baz"]},
        )

    def test_a2_adding_array_element(self):
        self.assertEqual(
            apply_patch(
                {"foo": ["bar", "baz"]},
                [{"op": "add", "path": "/foo/-", "value": ["abc", "def"]}],
            ),
            {"foo": ["bar", "baz", ["abc", "def"]]},
        )

    def test_a3_removing_object_member(self):
        self.assertEqual(
            apply_patch(
                {"baz": "qux", "foo": "bar"},
                [{"op": "remove", "path": "/baz"}],
            ),
            {"foo": "bar"},
        )

    def test_a4_removing_array_element(self):
        self.assertEqual(
            apply_patch(
                {"foo": ["bar", "qux", "baz"]},
                [{"op": "remove", "path": "/foo/1"}],
            ),
            {"foo": ["bar", "baz"]},
        )

    def test_a5_replacing_value(self):
        self.assertEqual(
            apply_patch(
                {"baz": "qux", "foo": "bar"},
                [{"op": "replace", "path": "/baz", "value": "boo"}],
            ),
            {"baz": "boo", "foo": "bar"},
        )

    def test_a6_moving_value(self):
        self.assertEqual(
            apply_patch(
                {"foo": {"bar": "baz", "waldo": "fred"}, "qux": {"corge": "grault"}},
                [{"op": "move", "from": "/foo/waldo", "path": "/qux/thud"}],
            ),
            {"foo": {"bar": "baz"}, "qux": {"corge": "grault", "thud": "fred"}},
        )

    def test_a7_moving_array_element(self):
        self.assertEqual(
            apply_patch(
                {"foo": ["all", "grass", "cows", "eat"]},
                [{"op": "move", "from": "/foo/1", "path": "/foo/3"}],
            ),
            {"foo": ["all", "cows", "eat", "grass"]},
        )

    def test_a8_testing_value_success(self):
        self.assertEqual(
            apply_patch(
                {"baz": "qux", "foo": ["a", 2, "c"]},
                [
                    {"op": "test", "path": "/baz", "value": "qux"},
                    {"op": "test", "path": "/foo/1", "value": 2},
                ],
            ),
            {"baz": "qux", "foo": ["a", 2, "c"]},
        )

    def test_a9_adding_nested_member(self):
        self.assertEqual(
            apply_patch(
                {"foo": "bar"},
                [{"op": "add", "path": "/child", "value": {"grandchild": {}}}],
            ),
            {"foo": "bar", "child": {"grandchild": {}}},
        )

    def test_a10_ignoring_unrecognized_elements(self):
        # Non-member members of the operation object must be tolerated.
        self.assertEqual(
            apply_patch(
                {"foo": "bar"},
                [{"op": "add", "path": "/baz", "value": "qux", "xyz": 1}],
            ),
            {"foo": "bar", "baz": "qux"},
        )

    def test_a11_adding_to_nonexistent_target(self):
        raised({"foo": "bar"}, [{"op": "add", "path": "/baz/bat", "value": "qux"}])

    def test_a12_adding_to_nonexistent_array_index(self):
        raised(
            {"a": {"b": ["d"]}},
            [{"op": "add", "path": "/a/b/2", "value": "c"}],
        )

    def test_a13_invalid_json_patch_document(self):
        raised(
            {"foo": "bar"},
            [{"op": "invalid", "path": "/foo", "value": "baz"}],
        )
        raised({"foo": "bar"}, [{"op": "copy", "from": None, "path": "/baz"}])

    def test_a14_escaping_slash(self):
        doc = {"a/b": 1, "m~n": 2, "/": 3, "~1": 4}
        patch = [
            {"op": "test", "path": "/a~1b", "value": 1},
            {"op": "test", "path": "/m~0n", "value": 2},
            {"op": "test", "path": "/~1", "value": 3},
            {"op": "test", "path": "/~01", "value": 4},
        ]
        self.assertEqual(apply_patch(doc, patch), doc)

    def test_a15_comparing_strings_and_numbers(self):
        patch = [
            {"op": "test", "path": "/baz", "value": 1},
            {"op": "test", "path": "/foo", "value": "a"},
        ]
        self.assertEqual(
            apply_patch({"baz": 1, "foo": "a"}, patch),
            {"baz": 1, "foo": "a"},
        )
        raised({"baz": "1", "foo": "a"}, patch)
        raised({"baz": 1, "foo": "b"}, patch)

    def test_a16_adding_array_value(self):
        self.assertEqual(
            apply_patch(
                {"foo": ["bar"]},
                [{"op": "add", "path": "/foo/-", "value": ["qux", "flux"]}],
            ),
            {"foo": ["bar", ["qux", "flux"]]},
        )


class PointerSyntax(unittest.TestCase):
    """RFC 6901 token decoding and index rules."""

    def test_empty_pointer_addresses_whole_document(self):
        self.assertEqual(apply_patch({"a": 1}, []), {"a": 1})
        self.assertEqual(
            apply_patch("scalar", [{"op": "replace", "path": "", "value": 5}]), 5
        )
        self.assertEqual(
            apply_patch(1, [{"op": "add", "path": "", "value": None}]), None
        )

    def test_escape_decoding(self):
        doc = {"a/b": 1, "a~b": 2, "": 3}
        patch = [
            {"op": "test", "path": "/a~1b", "value": 1},
            {"op": "test", "path": "/a~0b", "value": 2},
            {"op": "test", "path": "/", "value": 3},
        ]
        self.assertEqual(apply_patch(doc, patch), doc)

    def test_add_replaces_existing_member(self):
        self.assertEqual(
            apply_patch({"a": 1}, [{"op": "add", "path": "/a", "value": 2}]),
            {"a": 2},
        )

    def test_add_appends_with_dash_and_at_length(self):
        self.assertEqual(
            apply_patch([1], [{"op": "add", "path": "/-", "value": 2}]), [1, 2]
        )
        self.assertEqual(
            apply_patch([1], [{"op": "add", "path": "/1", "value": 2}]), [1, 2]
        )

    def test_invalid_pointers(self):
        doc = {"a": 1}
        raised(doc, [{"op": "add", "path": "a", "value": 2}])  # no leading '/'
        raised(doc, [{"op": "test", "path": "/a~2", "value": 1}])  # bad escape
        raised(doc, [{"op": "test", "path": "/a~", "value": 1}])  # dangling '~'
        raised(doc, [{"op": "test", "path": 5, "value": 1}])  # not a string
        raised(doc, [{"op": "test", "value": 1}])  # missing path

    def test_invalid_array_indices(self):
        doc = {"a": [0, 1]}
        raised(doc, [{"op": "test", "path": "/a/01", "value": 0}])  # leading zero
        raised(doc, [{"op": "test", "path": "/a/x", "value": 0}])  # not a number
        raised(doc, [{"op": "test", "path": "/a/", "value": 0}])  # empty token
        raised(doc, [{"op": "test", "path": "/a/2", "value": 0}])  # out of range
        raised(doc, [{"op": "test", "path": "/a/-", "value": 0}])  # '-' unaddressable


class OperationErrors(unittest.TestCase):
    def test_bad_patch_shape(self):
        raised({"a": 1}, {"op": "add", "path": "/a", "value": 2})  # not a list
        raised({"a": 1}, ["not-an-object"])  # op not an object
        raised({"a": 1}, [{}])  # missing 'op'
        raised({"a": 1}, [{"op": 3, "path": "/a"}])  # op not a string
        raised({"a": 1}, [{"op": "bogus", "path": "/a"}])  # unknown op

    def test_missing_required_members(self):
        raised({"a": 1}, [{"op": "add", "path": "/b"}])  # no value
        raised({"a": 1}, [{"op": "test", "path": "/a"}])  # no value
        raised({"a": 1}, [{"op": "move", "path": "/b"}])  # no from
        raised({"a": 1}, [{"op": "copy", "from": "/a"}])  # no path

    def test_add_targets(self):
        raised(1, [{"op": "add", "path": "/x", "value": 2}])  # parent is scalar
        raised({"a": 1}, [{"op": "add", "path": "/a/b", "value": 2}])  # scalar member
        raised({"a": [1]}, [{"op": "add", "path": "/a/2", "value": 2}])  # beyond end

    def test_replace_targets(self):
        raised({"a": 1}, [{"op": "replace", "path": "/b", "value": 2}])
        raised({"a": [1]}, [{"op": "replace", "path": "/a/1", "value": 2}])
        raised({"a": [1]}, [{"op": "replace", "path": "/a/-", "value": 2}])

    def test_remove_targets(self):
        raised({"a": 1}, [{"op": "remove", "path": "/b"}])
        raised({"a": [1]}, [{"op": "remove", "path": "/a/1"}])
        raised({"a": [1]}, [{"op": "remove", "path": "/a/-"}])
        raised({"a": 1}, [{"op": "remove", "path": ""}])  # cannot remove the root

    def test_move_and_copy_sources(self):
        raised({"a": 1}, [{"op": "move", "from": "/b", "path": "/c"}])
        raised({"a": 1}, [{"op": "copy", "from": "/b", "path": "/c"}])
        raised({"a": {"b": 1}}, [{"op": "move", "from": "/a", "path": "/a/b"}])
        raised({"a": 1}, [{"op": "move", "from": "", "path": "/b"}])

    def test_test_target(self):
        raised({"a": 1}, [{"op": "test", "path": "/b", "value": 1}])
        raised({"a": [1]}, [{"op": "test", "path": "/a/1", "value": 1}])

    def test_json_equality(self):
        # 1 and 1.0 are equal numbers; true is not 1; "" is not 0.
        self.assertEqual(
            apply_patch({"a": 1}, [{"op": "test", "path": "/a", "value": 1.0}]),
            {"a": 1},
        )
        raised({"a": 1}, [{"op": "test", "path": "/a", "value": True}])
        raised({"a": 0}, [{"op": "test", "path": "/a", "value": False}])
        raised({"a": ""}, [{"op": "test", "path": "/a", "value": 0}])
        raised({"a": {"b": [1, 2]}}, [{"op": "test", "path": "/a", "value": {"b": [2, 1]}}])
        self.assertEqual(
            apply_patch(
                {"a": {"b": [1, 2]}}, [{"op": "test", "path": "/a", "value": {"b": [1, 2]}}]
            ),
            {"a": {"b": [1, 2]}},
        )

    def test_move_within_array(self):
        # Removing first shifts later indices; add happens after removal.
        self.assertEqual(
            apply_patch([1, 2, 3], [{"op": "move", "from": "/0", "path": "/1"}]),
            [2, 1, 3],
        )
        self.assertEqual(
            apply_patch([1, 2, 3], [{"op": "move", "from": "/0", "path": "/-"}]),
            [2, 3, 1],
        )

    def test_move_to_same_location(self):
        self.assertEqual(
            apply_patch({"a": 1}, [{"op": "move", "from": "/a", "path": "/a"}]),
            {"a": 1},
        )


class Immutability(unittest.TestCase):
    def test_doc_and_patch_unchanged_after_success(self):
        doc = {"a": [1, {"b": 2}], "c": {"d": 3}}
        patch = [
            {"op": "add", "path": "/c/e", "value": {"f": 4}},
            {"op": "remove", "path": "/a/0"},
            {"op": "move", "from": "/c/d", "path": "/g"},
        ]
        doc_copy = copy.deepcopy(doc)
        patch_copy = copy.deepcopy(patch)
        apply_patch(doc, patch)
        self.assertEqual(doc, doc_copy)
        self.assertEqual(patch, patch_copy)

    def test_doc_unchanged_after_error(self):
        doc = {"a": [1, 2]}
        patch = [
            {"op": "add", "path": "/b", "value": 9},
            {"op": "add", "path": "/a/x", "value": 3},  # fails
        ]
        raised(doc, patch)
        self.assertEqual(doc, {"a": [1, 2]})

    def test_result_shares_nothing_with_patch(self):
        value = {"nested": [1, 2]}
        patch = [{"op": "add", "path": "/b", "value": value}]
        result = apply_patch({"a": 1}, patch)
        result["b"]["nested"].append(3)
        self.assertEqual(value, {"nested": [1, 2]})
        self.assertEqual(patch[0]["value"], {"nested": [1, 2]})

    def test_result_shares_nothing_with_doc(self):
        doc = {"a": [1, 2], "b": {"c": 3}}
        patch = [{"op": "replace", "path": "/a/0", "value": 9}]
        result = apply_patch(doc, patch)
        result["b"]["c"] = 99
        self.assertEqual(doc, {"a": [1, 2], "b": {"c": 3}})

    def test_patch_error_is_value_error(self):
        self.assertTrue(issubclass(PatchError, ValueError))


class SuccessiveOperations(unittest.TestCase):
    def test_operations_see_prior_results(self):
        patch = [
            {"op": "add", "path": "/a", "value": [1]},
            {"op": "add", "path": "/a/-", "value": 2},
            {"op": "copy", "from": "/a/1", "path": "/b"},
            {"op": "replace", "path": "/b", "value": 3},
            {"op": "test", "path": "/a", "value": [1, 2]},
        ]
        self.assertEqual(
            apply_patch({}, patch), {"a": [1, 2], "b": 3}
        )

    def test_empty_patch_returns_equal_doc(self):
        doc = {"deep": {"list": [1, {"x": None}]}}
        self.assertEqual(apply_patch(doc, []), doc)


if __name__ == "__main__":
    unittest.main()
