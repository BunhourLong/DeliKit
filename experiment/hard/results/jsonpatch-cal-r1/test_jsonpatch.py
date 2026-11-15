"""Tests for RFC 6902 JSON Patch / RFC 6901 JSON Pointer behaviour."""

import copy
import unittest

from jsonpatch import PatchError, apply_patch


def patch_one(doc, operation):
    """Convenience: apply a single operation and return the result."""
    return apply_patch(doc, [operation])


class AddTests(unittest.TestCase):
    def test_add_object_member(self):
        self.assertEqual(
            patch_one({"foo": "bar"}, {"op": "add", "path": "/baz", "value": "qux"}),
            {"foo": "bar", "baz": "qux"},
        )

    def test_add_overwrites_existing_member(self):
        self.assertEqual(
            patch_one({"a": 1}, {"op": "add", "path": "/a", "value": 2}),
            {"a": 2},
        )

    def test_add_nested_object_member(self):
        self.assertEqual(
            patch_one(
                {"a": {"b": 1}},
                {"op": "add", "path": "/a/c", "value": [1]},
            ),
            {"a": {"b": 1, "c": [1]}},
        )

    def test_add_array_insert_middle(self):
        self.assertEqual(
            patch_one(
                {"foo": ["bar", "baz"]},
                {"op": "add", "path": "/foo/1", "value": "qux"},
            ),
            {"foo": ["bar", "qux", "baz"]},
        )

    def test_add_array_at_end_index(self):
        self.assertEqual(
            patch_one(
                {"foo": ["bar"]},
                {"op": "add", "path": "/foo/1", "value": "baz"},
            ),
            {"foo": ["bar", "baz"]},
        )

    def test_add_array_dash_appends(self):
        self.assertEqual(
            patch_one(
                {"foo": ["bar"]},
                {"op": "add", "path": "/foo/-", "value": ["abc", "def"]},
            ),
            {"foo": ["bar", ["abc", "def"]]},
        )

    def test_add_into_empty_list(self):
        self.assertEqual(
            patch_one({"foo": []}, {"op": "add", "path": "/foo/0", "value": 1}),
            {"foo": [1]},
        )

    def test_add_null_value(self):
        self.assertEqual(
            patch_one({}, {"op": "add", "path": "/a", "value": None}),
            {"a": None},
        )

    def test_add_root_replaces_document(self):
        self.assertEqual(
            patch_one({"a": 1}, {"op": "add", "path": "", "value": [1, 2]}),
            [1, 2],
        )
        self.assertEqual(
            patch_one(None, {"op": "add", "path": "", "value": {"a": 1}}),
            {"a": 1},
        )
        self.assertEqual(
            patch_one(7, {"op": "add", "path": "", "value": "x"}),
            "x",
        )

    def test_add_index_beyond_end_fails(self):
        with self.assertRaises(PatchError):
            patch_one({"foo": [1, 2]}, {"op": "add", "path": "/foo/3", "value": 3})

    def test_add_missing_parent_fails(self):
        with self.assertRaises(PatchError):
            patch_one({}, {"op": "add", "path": "/a/b", "value": 1})

    def test_add_into_scalar_fails(self):
        with self.assertRaises(PatchError):
            patch_one({"a": "str"}, {"op": "add", "path": "/a/0", "value": 1})

    def test_add_dash_as_intermediate_token_fails(self):
        with self.assertRaises(PatchError):
            patch_one({"a": [1]}, {"op": "add", "path": "/a/-/b", "value": 1})


class RemoveTests(unittest.TestCase):
    def test_remove_object_member(self):
        self.assertEqual(
            patch_one({"a": 1, "b": 2}, {"op": "remove", "path": "/b"}),
            {"a": 1},
        )

    def test_remove_array_element(self):
        self.assertEqual(
            patch_one({"foo": ["bar", "baz", "qux"]}, {"op": "remove", "path": "/foo/1"}),
            {"foo": ["bar", "qux"]},
        )

    def test_remove_missing_member_fails(self):
        with self.assertRaises(PatchError):
            patch_one({"a": 1}, {"op": "remove", "path": "/b"})

    def test_remove_array_index_out_of_range_fails(self):
        with self.assertRaises(PatchError):
            patch_one({"foo": [1]}, {"op": "remove", "path": "/foo/1"})

    def test_remove_dash_fails(self):
        with self.assertRaises(PatchError):
            patch_one({"foo": [1]}, {"op": "remove", "path": "/foo/-"})

    def test_remove_root_fails(self):
        with self.assertRaises(PatchError):
            patch_one({"a": 1}, {"op": "remove", "path": ""})


class ReplaceTests(unittest.TestCase):
    def test_replace_object_member(self):
        self.assertEqual(
            patch_one({"baz": "qux", "foo": "bar"}, {"op": "replace", "path": "/baz", "value": "boo"}),
            {"baz": "boo", "foo": "bar"},
        )

    def test_replace_array_element(self):
        self.assertEqual(
            patch_one({"foo": ["a", "b"]}, {"op": "replace", "path": "/foo/0", "value": "z"}),
            {"foo": ["z", "b"]},
        )

    def test_replace_root(self):
        self.assertEqual(
            patch_one({"a": 1}, {"op": "replace", "path": "", "value": [1]}),
            [1],
        )
        self.assertEqual(
            patch_one(1, {"op": "replace", "path": "", "value": 2}),
            2,
        )

    def test_replace_missing_target_fails(self):
        with self.assertRaises(PatchError):
            patch_one({"a": 1}, {"op": "replace", "path": "/b", "value": 2})

    def test_replace_array_out_of_range_fails(self):
        with self.assertRaises(PatchError):
            patch_one({"foo": [1]}, {"op": "replace", "path": "/foo/1", "value": 2})

    def test_replace_dash_fails(self):
        with self.assertRaises(PatchError):
            patch_one({"foo": [1]}, {"op": "replace", "path": "/foo/-", "value": 2})


class MoveTests(unittest.TestCase):
    def test_move_object_member(self):
        self.assertEqual(
            patch_one(
                {"foo": ["all", "grass", "cows", "eat"], "bar": 1},
                {"op": "move", "from": "/bar", "path": "/baz"},
            ),
            {"foo": ["all", "grass", "cows", "eat"], "baz": 1},
        )

    def test_move_array_element_shifts_indices(self):
        self.assertEqual(
            patch_one(
                {"foo": ["all", "grass", "cows", "eat"]},
                {"op": "move", "from": "/foo/0", "path": "/foo/2"},
            ),
            {"foo": ["grass", "cows", "all", "eat"]},
        )

    def test_move_object_into_array(self):
        self.assertEqual(
            patch_one(
                {"baz": {"qux": "corge"}, "foo": ["a", "b"]},
                {"op": "move", "from": "/baz", "path": "/foo/0"},
            ),
            {"foo": [{"qux": "corge"}, "a", "b"]},
        )

    def test_move_to_same_location_is_noop(self):
        self.assertEqual(
            patch_one({"a": 1}, {"op": "move", "from": "/a", "path": "/a"}),
            {"a": 1},
        )

    def test_move_root_to_root_is_noop(self):
        self.assertEqual(
            patch_one({"a": 1}, {"op": "move", "path": "", "from": ""}),
            {"a": 1},
        )

    def test_move_to_root_replaces_document(self):
        self.assertEqual(
            patch_one({"a": {"b": 1}, "c": 2}, {"op": "move", "from": "/a", "path": ""}),
            {"b": 1},
        )

    def test_move_into_own_subtree_fails(self):
        with self.assertRaises(PatchError):
            patch_one({"a": {"b": 1}}, {"op": "move", "from": "/a", "path": "/a/b"})
        with self.assertRaises(PatchError):
            patch_one({"a": [1]}, {"op": "move", "from": "/a", "path": "/a/0/x"})
        with self.assertRaises(PatchError):
            patch_one({"a": 1}, {"op": "move", "from": "", "path": "/a"})

    def test_move_missing_from_fails(self):
        with self.assertRaises(PatchError):
            patch_one({"a": 1}, {"op": "move", "from": "/b", "path": "/c"})


class CopyTests(unittest.TestCase):
    def test_copy_object_member(self):
        self.assertEqual(
            patch_one(
                {"a": 1, "b": 2},
                {"op": "copy", "from": "/a", "path": "/c"},
            ),
            {"a": 1, "b": 2, "c": 1},
        )

    def test_copy_array_element(self):
        self.assertEqual(
            patch_one(
                {"foo": ["bar", "baz"]},
                {"op": "copy", "from": "/foo/0", "path": "/foo/2"},
            ),
            {"foo": ["bar", "baz", "bar"]},
        )

    def test_copy_creates_independent_value(self):
        result = patch_one({"a": [1, {"b": 2}]}, {"op": "copy", "from": "/a", "path": "/b"})
        self.assertEqual(result, {"a": [1, {"b": 2}], "b": [1, {"b": 2}]})
        self.assertIsNot(result["a"], result["b"])
        self.assertIsNot(result["a"][1], result["b"][1])
        result["b"][1]["b"] = 99
        self.assertEqual(result["a"], [1, {"b": 2}])

    def test_copy_root_to_root(self):
        self.assertEqual(
            patch_one({"a": {"b": 1}}, {"op": "copy", "from": "", "path": ""}),
            {"a": {"b": 1}},
        )

    def test_copy_to_root_replaces_document(self):
        self.assertEqual(
            patch_one({"a": {"b": 1}, "c": 2}, {"op": "copy", "from": "/a", "path": ""}),
            {"b": 1},
        )

    def test_copy_missing_from_fails(self):
        with self.assertRaises(PatchError):
            patch_one({"a": 1}, {"op": "copy", "from": "/b", "path": "/c"})


class TestTests(unittest.TestCase):
    def test_test_success_returns_document(self):
        doc = {"a": 1, "b": [1, {"c": None}]}
        self.assertEqual(
            patch_one(doc, {"op": "test", "path": "/a", "value": 1}),
            {"a": 1, "b": [1, {"c": None}]},
        )

    def test_test_failure_fails(self):
        with self.assertRaises(PatchError):
            patch_one({"a": 1}, {"op": "test", "path": "/a", "value": 2})

    def test_test_missing_target_fails(self):
        with self.assertRaises(PatchError):
            patch_one({"a": 1}, {"op": "test", "path": "/b", "value": 1})

    def test_test_root(self):
        self.assertEqual(patch_one(1, {"op": "test", "path": "", "value": 1}), 1)
        with self.assertRaises(PatchError):
            patch_one(1, {"op": "test", "path": "", "value": 2})

    def test_test_int_and_float_numbers_equal(self):
        self.assertEqual(patch_one({"a": 1}, {"op": "test", "path": "/a", "value": 1.0}), {"a": 1})

    def test_test_bool_is_not_number(self):
        with self.assertRaises(PatchError):
            patch_one({"a": True}, {"op": "test", "path": "/a", "value": 1})
        with self.assertRaises(PatchError):
            patch_one({"a": 0}, {"op": "test", "path": "/a", "value": False})

    def test_test_deep_equality(self):
        doc = {"a": [1, {"b": [True, None, "x"]}]}
        self.assertEqual(
            patch_one(doc, {"op": "test", "path": "/a", "value": [1, {"b": [True, None, "x"]}]}),
            doc,
        )
        with self.assertRaises(PatchError):
            patch_one(doc, {"op": "test", "path": "/a", "value": [1, {"b": [1, None, "x"]}]})

    def test_test_scalar_target_fails(self):
        with self.assertRaises(PatchError):
            patch_one({"a": "s"}, {"op": "test", "path": "/a/x", "value": 1})


class PointerTests(unittest.TestCase):
    def test_escaped_slash_and_tilde(self):
        doc = {"a/b": 1, "m~n": 2, "": 3}
        self.assertEqual(patch_one(doc, {"op": "test", "path": "/a~1b", "value": 1}), doc)
        self.assertEqual(patch_one(doc, {"op": "test", "path": "/m~0n", "value": 2}), doc)
        self.assertEqual(patch_one(doc, {"op": "test", "path": "/", "value": 3}), doc)

    def test_add_with_escaped_key(self):
        self.assertEqual(
            patch_one({}, {"op": "add", "path": "/x~1y~0z", "value": 1}),
            {"x/y~z": 1},
        )

    def test_invalid_escape_fails(self):
        for bad in ("/a~2", "/a~", "~", "/~"):
            with self.assertRaises(PatchError, msg=bad):
                patch_one({"a": 1}, {"op": "test", "path": bad, "value": 1})

    def test_pointer_must_start_with_slash(self):
        with self.assertRaises(PatchError):
            patch_one({"a": 1}, {"op": "test", "path": "a", "value": 1})

    def test_numeric_object_key_is_not_array_index(self):
        self.assertEqual(
            patch_one({"0": "x"}, {"op": "test", "path": "/0", "value": "x"}),
            {"0": "x"},
        )

    def test_leading_zero_index_fails(self):
        with self.assertRaises(PatchError):
            patch_one({"a": [1, 2]}, {"op": "replace", "path": "/a/01", "value": 3})

    def test_non_numeric_index_into_array_fails(self):
        with self.assertRaises(PatchError):
            patch_one({"a": [1, 2]}, {"op": "remove", "path": "/a/x"})

    def test_negative_index_fails(self):
        with self.assertRaises(PatchError):
            patch_one({"a": [1, 2]}, {"op": "remove", "path": "/a/-1"})

    def test_empty_token_in_dict_key(self):
        self.assertEqual(
            patch_one({"": {"": 1}}, {"op": "test", "path": "//", "value": 1}),
            {"": {"": 1}},
        )


class MalformedPatchTests(unittest.TestCase):
    def test_unknown_op_fails(self):
        with self.assertRaises(PatchError):
            patch_one({"a": 1}, {"op": "frobnicate", "path": "/a"})

    def test_missing_op_fails(self):
        with self.assertRaises(PatchError):
            patch_one({"a": 1}, {"path": "/a"})

    def test_non_string_op_fails(self):
        with self.assertRaises(PatchError):
            patch_one({"a": 1}, {"op": 5, "path": "/a"})

    def test_missing_path_fails(self):
        with self.assertRaises(PatchError):
            patch_one({"a": 1}, {"op": "remove"})

    def test_non_string_path_fails(self):
        with self.assertRaises(PatchError):
            patch_one({"a": 1}, {"op": "remove", "path": 3})

    def test_missing_value_fails(self):
        for op in ("add", "replace", "test"):
            with self.assertRaises(PatchError, msg=op):
                patch_one({"a": 1}, {"op": op, "path": "/a"})

    def test_missing_from_fails(self):
        for op in ("move", "copy"):
            with self.assertRaises(PatchError, msg=op):
                patch_one({"a": 1}, {"op": op, "path": "/b"})

    def test_patch_must_be_list(self):
        with self.assertRaises(PatchError):
            apply_patch({"a": 1}, {"op": "remove", "path": "/a"})

    def test_operations_must_be_objects(self):
        with self.assertRaises(PatchError):
            apply_patch({"a": 1}, ["nope"])

    def test_patch_error_is_value_error(self):
        self.assertTrue(issubclass(PatchError, ValueError))


class DocumentSafetyTests(unittest.TestCase):
    def test_empty_patch_returns_equal_document(self):
        doc = {"a": [1, {"b": 2}]}
        self.assertEqual(apply_patch(doc, []), doc)

    def test_document_not_modified_on_success(self):
        doc = {"a": [1, 2], "b": {"c": 3}}
        snapshot = copy.deepcopy(doc)
        apply_patch(
            doc,
            [
                {"op": "add", "path": "/d", "value": 4},
                {"op": "remove", "path": "/a/0"},
                {"op": "replace", "path": "/b/c", "value": 5},
            ],
        )
        self.assertEqual(doc, snapshot)

    def test_document_not_modified_after_error(self):
        doc = {"a": [1, 2], "b": 5}
        snapshot = copy.deepcopy(doc)
        with self.assertRaises(PatchError):
            apply_patch(
                doc,
                [
                    {"op": "remove", "path": "/b"},
                    {"op": "add", "path": "/a/5", "value": 9},
                ],
            )
        self.assertEqual(doc, snapshot)

    def test_result_shares_no_mutable_data_with_patch(self):
        value = {"x": [1, 2]}
        patch = [{"op": "add", "path": "/a", "value": value}]
        result = apply_patch({}, patch)
        result["a"]["x"].append(3)
        self.assertEqual(value, {"x": [1, 2]})
        self.assertEqual(patch, [{"op": "add", "path": "/a", "value": {"x": [1, 2]}}])
        self.assertIsNot(result["a"], value)

    def test_result_shares_no_mutable_data_with_document(self):
        doc = {"a": [1, {"b": 2}]}
        result = apply_patch(doc, [])
        result["a"][1]["b"] = 99
        self.assertEqual(doc, {"a": [1, {"b": 2}]})

    def test_patch_not_modified_by_move_or_copy(self):
        doc = {"a": [1, 2], "b": 3}
        snapshot = copy.deepcopy(doc)
        apply_patch(
            doc,
            [
                {"op": "move", "from": "/b", "path": "/c"},
                {"op": "copy", "from": "/a", "path": "/d"},
            ],
        )
        self.assertEqual(doc, snapshot)


class SequenceTests(unittest.TestCase):
    def test_multiple_operations_apply_in_order(self):
        result = apply_patch(
            {"a": 1},
            [
                {"op": "add", "path": "/b", "value": 2},
                {"op": "replace", "path": "/a", "value": 3},
                {"op": "add", "path": "/c", "value": []},
                {"op": "add", "path": "/c/-", "value": "x"},
                {"op": "add", "path": "/c/-", "value": "y"},
            ],
        )
        self.assertEqual(result, {"a": 3, "b": 2, "c": ["x", "y"]})

    def test_operations_see_previous_operations_results(self):
        result = apply_patch(
            {},
            [
                {"op": "add", "path": "/a", "value": []},
                {"op": "add", "path": "/a/0", "value": 1},
            ],
        )
        self.assertEqual(result, {"a": [1]})

    def test_nested_document(self):
        doc = {"a": {"b": {"c": [1, [2, 3]]}}}
        result = apply_patch(
            doc,
            [
                {"op": "replace", "path": "/a/b/c/1/0", "value": "two"},
                {"op": "copy", "from": "/a/b", "path": "/d"},
            ],
        )
        self.assertEqual(result, {"a": {"b": {"c": [1, ["two", 3]]}}, "d": {"c": [1, ["two", 3]]}})


if __name__ == "__main__":
    unittest.main()
