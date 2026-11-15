"""Tests for RFC 6902 JSON Patch in jsonpatch.py."""

import unittest

from jsonpatch import PatchError, apply_patch


class AddAndReplace(unittest.TestCase):
    def test_add_and_replace(self):
        patch = [
            {"op": "add", "path": "/b", "value": 2},
            {"op": "replace", "path": "/a", "value": 3},
        ]
        self.assertEqual(apply_patch({"a": 1}, patch), {"a": 3, "b": 2})

    def test_add_overwrites_existing_member(self):
        self.assertEqual(
            apply_patch({"foo": None}, [{"op": "add", "path": "/foo", "value": 1}]),
            {"foo": 1})

    def test_add_nested_value(self):
        patch = [{"op": "add", "path": "/child", "value": {"grandchild": {}}}]
        self.assertEqual(
            apply_patch({"foo": "bar"}, patch),
            {"foo": "bar", "child": {"grandchild": {}}})

    def test_add_missing_parent_fails(self):
        with self.assertRaises(PatchError):
            apply_patch({"q": {"bar": 2}}, [{"op": "add", "path": "/a/b", "value": 1}])
        with self.assertRaises(PatchError):
            apply_patch({"foo": "bar"}, [{"op": "add", "path": "/baz/bat", "value": "qux"}])
        self.assertEqual(apply_patch({"foo": "bar"}, []), {"foo": "bar"})

    def test_add_at_root_replaces_document(self):
        self.assertEqual(
            apply_patch({"foo": "bar"}, [{"op": "add", "path": "", "value": []}]), [])
        self.assertEqual(
            apply_patch([], [{"op": "add", "path": "", "value": {}}]), {})

    def test_replace_whole_document(self):
        self.assertEqual(
            apply_patch(
                {"foo": "bar"},
                [{"op": "replace", "path": "", "value": {"baz": "qux"}}]),
            {"baz": "qux"})

    def test_replace_missing_target_fails(self):
        with self.assertRaises(PatchError):
            apply_patch(
                {"bar": "baz"},
                [{"op": "replace", "path": "/foo/bar", "value": False}])

    def test_replace_accepts_null_value(self):
        self.assertEqual(
            apply_patch(
                {"foo": "bar"}, [{"op": "replace", "path": "/foo", "value": None}]),
            {"foo": None})

    def test_scalar_document_replace(self):
        # The RFC example suite leaves this implementation-defined, but a
        # root replace must work like remove+add on the root.
        self.assertEqual(
            apply_patch("foo", [{"op": "replace", "path": "", "value": "bar"}]), "bar")


class ArrayOperations(unittest.TestCase):
    def test_add_inserts(self):
        self.assertEqual(
            apply_patch(
                ["foo", "sil"], [{"op": "add", "path": "/1", "value": "bar"}]),
            ["foo", "bar", "sil"])
        self.assertEqual(
            apply_patch(
                ["foo", "sil"], [{"op": "add", "path": "/0", "value": "bar"}]),
            ["bar", "foo", "sil"])

    def test_add_at_end_and_dash(self):
        self.assertEqual(
            apply_patch(["foo"], [{"op": "add", "path": "/1", "value": "bar"}]),
            ["foo", "bar"])
        self.assertEqual(
            apply_patch([], [{"op": "add", "path": "/-", "value": "hi"}]), ["hi"])
        self.assertEqual(
            apply_patch([1, 2], [{"op": "add", "path": "/-", "value": 3}]),
            [1, 2, 3])

    def test_add_out_of_bounds(self):
        with self.assertRaises(PatchError):
            apply_patch({"bar": [1, 2]}, [{"op": "add", "path": "/bar/8", "value": "5"}])
        with self.assertRaises(PatchError):
            apply_patch({"bar": [1, 2]}, [{"op": "add", "path": "/bar/-1", "value": "5"}])
        with self.assertRaises(PatchError):
            apply_patch(["foo", "sil"], [{"op": "add", "path": "/3", "value": "bar"}])
        with self.assertRaises(PatchError):
            apply_patch(["foo", "sil"], [{"op": "add", "path": "/bar", "value": 42}])

    def test_bad_array_indices(self):
        for op in ("add", "replace", "remove", "test"):
            value = {"value": "x"} if op in ("add", "replace", "test") else {}
            patch = [dict({"op": op, "path": "/1e0"}, **value)]
            with self.assertRaises(PatchError, msg=op):
                apply_patch(["foo", "bar"], patch)
            with self.assertRaises(PatchError, msg=op):
                apply_patch(["foo", "bar"], [{"op": op, "path": "/00", "value": "x"}])
            with self.assertRaises(PatchError, msg=op):
                apply_patch(["foo", "bar"], [{"op": op, "path": "/01", "value": "x"}])
        with self.assertRaises(PatchError):
            apply_patch(["foo", "bar"], [{"op": "test", "path": "/1e0", "value": "bar"}])

    def test_numeric_strings_are_object_keys(self):
        self.assertEqual(
            apply_patch({"foo": 1}, [{"op": "add", "path": "/0", "value": "bar"}]),
            {"foo": 1, "0": "bar"})
        self.assertEqual(
            apply_patch({"1e0": "foo"}, [{"op": "test", "path": "/1e0", "value": "foo"}]),
            {"1e0": "foo"})

    def test_remove_from_array(self):
        self.assertEqual(
            apply_patch([1, 2, 3, 4], [{"op": "remove", "path": "/0"}]), [2, 3, 4])
        self.assertEqual(
            apply_patch(
                [1, 2, 3, 4],
                [{"op": "remove", "path": "/1"}, {"op": "remove", "path": "/2"}]),
            [1, 3])

    def test_remove_missing_fails(self):
        with self.assertRaises(PatchError):
            apply_patch({"foo": "bar"}, [{"op": "remove", "path": "/baz"}])
        with self.assertRaises(PatchError):
            apply_patch({"foo": "bar"}, [{"op": "remove", "path": "/missing1/missing2"}])
        with self.assertRaises(PatchError):
            apply_patch(["foo", "bar"], [{"op": "remove", "path": "/2"}])

    def test_replace_array_element(self):
        self.assertEqual(
            apply_patch(["foo"], [{"op": "replace", "path": "/0", "value": "bar"}]),
            ["bar"])
        self.assertEqual(
            apply_patch(["foo", "sil"],
                        [{"op": "replace", "path": "/1", "value": ["bar", "baz"]}]),
            ["foo", ["bar", "baz"]])


class Pointers(unittest.TestCase):
    def test_empty_key_and_escapes(self):
        doc = {
            "foo": ["bar", "baz"],
            "": 0,
            "a/b": 1,
            "c%d": 2,
            "e^f": 3,
            "g|h": 4,
            "i\\j": 5,
            'k"l': 6,
            " ": 7,
            "m~n": 8,
        }
        patch = [
            {"op": "test", "path": "/foo", "value": ["bar", "baz"]},
            {"op": "test", "path": "/foo/0", "value": "bar"},
            {"op": "test", "path": "/", "value": 0},
            {"op": "test", "path": "/a~1b", "value": 1},
            {"op": "test", "path": "/c%d", "value": 2},
            {"op": "test", "path": "/e^f", "value": 3},
            {"op": "test", "path": "/g|h", "value": 4},
            {"op": "test", "path": "/i\\j", "value": 5},
            {"op": "test", "path": '/k"l', "value": 6},
            {"op": "test", "path": "/ ", "value": 7},
            {"op": "test", "path": "/m~0n", "value": 8},
        ]
        self.assertEqual(apply_patch(doc, patch), doc)

    def test_escape_ordering(self):
        doc = {"/": 9, "~1": 10}
        patch = [{"op": "test", "path": "/~01", "value": 10}]
        self.assertEqual(apply_patch(doc, patch), doc)

    def test_add_into_key_with_slash_and_tilde(self):
        self.assertEqual(
            apply_patch({}, [{"op": "add", "path": "/a~1b~0c", "value": 1}]),
            {"a/b~c": 1})

    def test_pointer_must_start_with_slash(self):
        with self.assertRaises(PatchError):
            apply_patch({}, [{"op": "add", "path": "foo", "value": "bar"}])

    def test_invalid_escape_fails(self):
        with self.assertRaises(PatchError):
            apply_patch({"a2": 1}, [{"op": "test", "path": "/a~2", "value": 1}])
        with self.assertRaises(PatchError):
            apply_patch({"a~": 1}, [{"op": "test", "path": "/a~", "value": 1}])

    def test_trailing_slash_is_empty_key(self):
        self.assertEqual(
            apply_patch({"foo": {}}, [{"op": "add", "path": "/foo/", "value": 1}]),
            {"foo": {"": 1}})


class TestOperation(unittest.TestCase):
    def test_passing_and_failing(self):
        doc = {"baz": "qux", "foo": ["a", 2, "c"]}
        patch = [
            {"op": "test", "path": "/baz", "value": "qux"},
            {"op": "test", "path": "/foo/1", "value": 2},
        ]
        self.assertEqual(apply_patch(doc, patch), doc)
        with self.assertRaises(PatchError):
            apply_patch({"baz": "qux"}, [{"op": "test", "path": "/baz", "value": "bar"}])

    def test_deep_rearrangement_is_equal(self):
        doc = {"foo": {"bar": [1, 2, 5, 4]}}
        patch = [{"op": "test", "path": "/foo", "value": {"bar": [1, 2, 5, 4]}}]
        self.assertEqual(apply_patch(doc, patch), doc)

    def test_type_differences_fail(self):
        with self.assertRaises(PatchError):
            apply_patch(
                {"foo": {"bar": [1, 2, 5, 4]}},
                [{"op": "test", "path": "/foo", "value": [1, 2]}])
        with self.assertRaises(PatchError):
            apply_patch({"a": 1}, [{"op": "test", "path": "/a", "value": True}])
        with self.assertRaises(PatchError):
            apply_patch({"a": True}, [{"op": "test", "path": "/a", "value": 1}])
        self.assertTrue(apply_patch(
            {"a": None}, [{"op": "test", "path": "/a", "value": None}]) == {"a": None})

    def test_whole_document(self):
        self.assertEqual(
            apply_patch({"foo": 1}, [{"op": "test", "path": "", "value": {"foo": 1}}]),
            {"foo": 1})

    def test_missing_value_member_fails(self):
        with self.assertRaises(PatchError):
            apply_patch([None], [{"op": "test", "path": "/0"}])
        with self.assertRaises(PatchError):
            apply_patch([False], [{"op": "test", "path": "/0"}])
        with self.assertRaises(PatchError):
            apply_patch([1], [{"op": "add", "path": "/-"}])
        with self.assertRaises(PatchError):
            apply_patch([1], [{"op": "replace", "path": "/0"}])


class MoveAndCopy(unittest.TestCase):
    def test_move_member(self):
        patch = [{"op": "move", "from": "/foo", "path": "/bar"}]
        self.assertEqual(
            apply_patch({"foo": 1, "baz": [{"qux": "hello"}]}, patch),
            {"baz": [{"qux": "hello"}], "bar": 1})

    def test_move_within_array(self):
        patch = [{"op": "move", "from": "/foo/1", "path": "/foo/3"}]
        self.assertEqual(
            apply_patch({"foo": ["all", "grass", "cows", "eat"]}, patch),
            {"foo": ["all", "cows", "eat", "grass"]})

    def test_move_same_location(self):
        self.assertEqual(
            apply_patch({"foo": 1}, [{"op": "move", "from": "/foo", "path": "/foo"}]),
            {"foo": 1})

    def test_move_deep(self):
        patch = [{"op": "move", "from": "/baz/0/qux", "path": "/baz/1"}]
        self.assertEqual(
            apply_patch({"baz": [{"qux": "hello"}], "bar": 1}, patch),
            {"baz": [{}, "hello"], "bar": 1})

    def test_move_missing_from_fails(self):
        with self.assertRaises(PatchError):
            apply_patch({"foo": 1}, [{"op": "move", "from": "/bar", "path": "/foo"}])
        with self.assertRaises(PatchError):
            apply_patch({"foo": 1}, [{"op": "move", "path": ""}])

    def test_move_of_null_value(self):
        self.assertEqual(
            apply_patch({"foo": None}, [{"op": "move", "from": "/foo", "path": "/bar"}]),
            {"bar": None})

    def test_copy(self):
        patch = [{"op": "copy", "from": "/baz/0", "path": "/boo"}]
        self.assertEqual(
            apply_patch({"baz": [{"qux": "hello"}], "bar": 1}, patch),
            {"baz": [{"qux": "hello"}], "bar": 1, "boo": {"qux": "hello"}})

    def test_copy_then_change_destination_or_source(self):
        doc = {"foo": {"bar": {"baz": [{"boo": "net"}]}}}
        patch = [
            {"op": "copy", "from": "/foo", "path": "/bak"},
            {"op": "replace", "path": "/bak/bar/baz/0/boo", "value": "qux"},
        ]
        self.assertEqual(
            apply_patch(doc, patch),
            {"foo": {"bar": {"baz": [{"boo": "net"}]}},
             "bak": {"bar": {"baz": [{"boo": "qux"}]}}})
        patch = [
            {"op": "copy", "from": "/foo", "path": "/bak"},
            {"op": "replace", "path": "/foo/bar/baz/0/boo", "value": "qux"},
        ]
        self.assertEqual(
            apply_patch(doc, patch),
            {"foo": {"bar": {"baz": [{"boo": "qux"}]}},
             "bak": {"bar": {"baz": [{"boo": "net"}]}}})

    def test_copy_missing_from_fails(self):
        with self.assertRaises(PatchError):
            apply_patch({"foo": 1}, [{"op": "copy", "from": "/bar", "path": "/foo"}])
        with self.assertRaises(PatchError):
            apply_patch([1], [{"op": "copy", "path": "/-"}])

    def test_move_root_fails(self):
        with self.assertRaises(PatchError):
            apply_patch({"a": 1}, [{"op": "move", "from": "", "path": "/b"}])


class PatchValidation(unittest.TestCase):
    def test_unrecognized_op(self):
        with self.assertRaises(PatchError):
            apply_patch({"foo": 1}, [{"op": "spam", "path": "/foo", "value": 1}])

    def test_missing_path(self):
        with self.assertRaises(PatchError):
            apply_patch({}, [{"op": "add", "value": "bar"}])

    def test_null_path(self):
        with self.assertRaises(PatchError):
            apply_patch({}, [{"op": "add", "path": None, "value": "bar"}])

    def test_non_object_operation(self):
        with self.assertRaises(PatchError):
            apply_patch({}, ["add"])
        with self.assertRaises(PatchError):
            apply_patch({}, [{"op": 1, "path": "/a", "value": 1}])

    def test_patch_must_be_a_list(self):
        with self.assertRaises(PatchError):
            apply_patch({}, {"op": "add", "path": "/a", "value": 1})
        with self.assertRaises(PatchError):
            apply_patch({}, "patch")

    def test_extra_members_are_ignored(self):
        patch = [{"op": "test", "path": "/foo", "value": 1, "spurious": 1}]
        self.assertEqual(apply_patch({"foo": 1}, patch), {"foo": 1})

    def test_capitalisation_is_case_sensitive(self):
        self.assertEqual(
            apply_patch(
                {"foo": "bar"}, [{"op": "add", "path": "/FOO", "value": "BAR"}]),
            {"foo": "bar", "FOO": "BAR"})

    def test_partial_patch_is_not_applied_after_error(self):
        doc = {"a": 1, "b": 2}
        patch = [
            {"op": "add", "path": "/c", "value": 3},
            {"op": "remove", "path": "/missing"},
        ]
        with self.assertRaises(PatchError):
            apply_patch(doc, patch)
        self.assertEqual(doc, {"a": 1, "b": 2})


class Immutability(unittest.TestCase):
    def test_doc_is_never_modified(self):
        doc = {"a": {"b": [1, 2]}, "c": 3}
        patch = [
            {"op": "add", "path": "/a/b/-", "value": 9},
            {"op": "replace", "path": "/c", "value": {"x": 1}},
            {"op": "remove", "path": "/a"},
        ]
        before = repr(doc)
        apply_patch(doc, patch)
        self.assertEqual(repr(doc), before)

    def test_patch_is_never_modified(self):
        doc = {"a": 1}
        value = {"list": [1, 2], "nested": {"x": 1}}
        patch = [{"op": "add", "path": "/b", "value": value}]
        before = repr(patch)
        apply_patch(doc, patch)
        self.assertEqual(repr(patch), before)

    def test_result_shares_no_mutable_data_with_patch(self):
        value = {"list": [1, 2], "nested": {"x": 1}}
        patch = [{"op": "add", "path": "/b", "value": value}]
        result = apply_patch({"a": 1}, patch)
        result["b"]["list"].append(3)
        result["b"]["nested"]["x"] = 99
        self.assertEqual(patch[0]["value"], {"list": [1, 2], "nested": {"x": 1}})

    def test_result_shares_nothing_with_doc(self):
        doc = {"a": [1, 2]}
        result = apply_patch(doc, [{"op": "add", "path": "/b", "value": 5}])
        result["a"].append(3)
        self.assertEqual(doc, {"a": [1, 2]})

    def test_copied_value_is_independent(self):
        doc = {"src": {"n": [1]}}
        result = apply_patch(doc, [{"op": "copy", "from": "/src", "path": "/dst"}])
        result["dst"]["n"].append(2)
        self.assertEqual(result["src"], {"n": [1]})


if __name__ == "__main__":
    unittest.main()
