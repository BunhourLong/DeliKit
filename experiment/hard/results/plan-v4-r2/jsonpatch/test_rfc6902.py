import copy
import unittest

from jsonpatch import PatchError, apply_patch


def raises_patch_error(doc, patch):
    """Assert apply_patch raises PatchError and leaves doc untouched."""
    before = copy.deepcopy(doc)
    try:
        apply_patch(doc, patch)
    except PatchError:
        pass
    else:
        raise AssertionError("PatchError was not raised")
    if doc != before:
        raise AssertionError("doc was modified by a failed patch")


class AddTests(unittest.TestCase):
    def test_add_to_object(self):
        self.assertEqual(
            apply_patch({"a": 1}, [{"op": "add", "path": "/b", "value": [1, 2]}]),
            {"a": 1, "b": [1, 2]},
        )

    def test_add_overwrites_object_member(self):
        self.assertEqual(
            apply_patch({"a": 1}, [{"op": "add", "path": "/a", "value": 2}]),
            {"a": 2},
        )

    def test_add_inserts_into_array(self):
        self.assertEqual(
            apply_patch({"a": [1, 3]}, [{"op": "add", "path": "/a/1", "value": 2}]),
            {"a": [1, 2, 3]},
        )

    def test_add_appends_with_dash(self):
        self.assertEqual(
            apply_patch({"a": [1]}, [{"op": "add", "path": "/a/-", "value": 2}]),
            {"a": [1, 2]},
        )

    def test_add_appends_to_empty_array(self):
        self.assertEqual(
            apply_patch({"a": []}, [{"op": "add", "path": "/a/-", "value": 1}]),
            {"a": [1]},
        )

    def test_add_at_end_of_array_is_allowed(self):
        self.assertEqual(
            apply_patch({"a": [1]}, [{"op": "add", "path": "/a/1", "value": 2}]),
            {"a": [1, 2]},
        )

    def test_add_replaces_whole_document_with_empty_path(self):
        self.assertEqual(
            apply_patch({"a": 1}, [{"op": "add", "path": "", "value": {"b": 2}}]),
            {"b": 2},
        )

    def test_add_nested(self):
        self.assertEqual(
            apply_patch(
                {"a": {"b": {}}},
                [{"op": "add", "path": "/a/b/c", "value": 1}],
            ),
            {"a": {"b": {"c": 1}}},
        )

    def test_add_missing_value(self):
        raises_patch_error({"a": 1}, [{"op": "add", "path": "/a"}])

    def test_add_missing_path(self):
        raises_patch_error({"a": 1}, [{"op": "add", "value": 1}])

    def test_add_to_nonexistent_parent(self):
        raises_patch_error({}, [{"op": "add", "path": "/a/b", "value": 1}])

    def test_add_descending_into_scalar(self):
        raises_patch_error({"a": 1}, [{"op": "add", "path": "/a/b", "value": 1}])

    def test_add_array_index_out_of_range(self):
        raises_patch_error({"a": [1]}, [{"op": "add", "path": "/a/2", "value": 1}])

    def test_add_array_index_non_numeric(self):
        raises_patch_error({"a": [1]}, [{"op": "add", "path": "/a/x", "value": 1}])

    def test_add_array_index_leading_zero(self):
        raises_patch_error({"a": [1]}, [{"op": "add", "path": "/a/01", "value": 2}])

    def test_add_array_index_zero_is_canonical(self):
        self.assertEqual(
            apply_patch({"a": [2]}, [{"op": "add", "path": "/a/0", "value": 1}]),
            {"a": [1, 2]},
        )

    def test_add_dash_invalid_without_append(self):
        # '-' is not a valid index for replace/remove, and never for objects.
        raises_patch_error({"a": [1]}, [{"op": "replace", "path": "/a/-", "value": 2}])
        raises_patch_error({"a": [1]}, [{"op": "remove", "path": "/a/-"}])
        raises_patch_error({"a": [1]}, [{"op": "test", "path": "/a/-", "value": 1}])


class RemoveTests(unittest.TestCase):
    def test_remove_object_member(self):
        self.assertEqual(
            apply_patch({"a": 1, "b": 2}, [{"op": "remove", "path": "/a"}]),
            {"b": 2},
        )

    def test_remove_array_element(self):
        self.assertEqual(
            apply_patch({"a": [1, 2, 3]}, [{"op": "remove", "path": "/a/0"}]),
            {"a": [2, 3]},
        )

    def test_remove_nonexistent_key(self):
        raises_patch_error({"a": 1}, [{"op": "remove", "path": "/b"}])

    def test_remove_nonexistent_parent(self):
        raises_patch_error({}, [{"op": "remove", "path": "/a/b"}])

    def test_remove_index_out_of_range(self):
        raises_patch_error({"a": [1]}, [{"op": "remove", "path": "/a/1"}])

    def test_remove_index_leading_zero(self):
        raises_patch_error({"a": [1]}, [{"op": "remove", "path": "/a/00"}])

    def test_remove_whole_document(self):
        raises_patch_error({"a": 1}, [{"op": "remove", "path": ""}])

    def test_remove_missing_path(self):
        raises_patch_error({"a": 1}, [{"op": "remove"}])


class ReplaceTests(unittest.TestCase):
    def test_replace_object_member(self):
        self.assertEqual(
            apply_patch({"a": 1}, [{"op": "replace", "path": "/a", "value": None}]),
            {"a": None},
        )

    def test_replace_array_element(self):
        self.assertEqual(
            apply_patch({"a": [1, 2]}, [{"op": "replace", "path": "/a/0", "value": 9}]),
            {"a": [9, 2]},
        )

    def test_replace_whole_document(self):
        self.assertEqual(
            apply_patch({"a": 1}, [{"op": "replace", "path": "", "value": 5}]), 5
        )

    def test_replace_nonexistent(self):
        raises_patch_error({"a": 1}, [{"op": "replace", "path": "/b", "value": 1}])

    def test_replace_array_index_out_of_range(self):
        raises_patch_error({"a": [1]}, [{"op": "replace", "path": "/a/1", "value": 1}])

    def test_replace_missing_value(self):
        raises_patch_error({"a": 1}, [{"op": "replace", "path": "/a"}])

    def test_replace_descending_into_scalar(self):
        raises_patch_error({"a": 1}, [{"op": "replace", "path": "/a/b", "value": 1}])


class MoveCopyTests(unittest.TestCase):
    def test_move_object_member(self):
        self.assertEqual(
            apply_patch(
                {"a": 1, "b": 2}, [{"op": "move", "from": "/a", "path": "/c"}]
            ),
            {"b": 2, "c": 1},
        )

    def test_move_array_element(self):
        self.assertEqual(
            apply_patch(
                {"a": [1, 2, 3]}, [{"op": "move", "from": "/a/2", "path": "/a/0"}]
            ),
            {"a": [3, 1, 2]},
        )

    def test_move_to_whole_document(self):
        self.assertEqual(
            apply_patch({"a": 1}, [{"op": "move", "from": "/a", "path": ""}]), 1
        )

    def test_copy_object_member(self):
        self.assertEqual(
            apply_patch(
                {"a": {"x": 1}}, [{"op": "copy", "from": "/a", "path": "/b"}]
            ),
            {"a": {"x": 1}, "b": {"x": 1}},
        )

    def test_copy_array_element(self):
        self.assertEqual(
            apply_patch(
                {"a": [1, 2]}, [{"op": "copy", "from": "/a/0", "path": "/a/-"}]
            ),
            {"a": [1, 2, 1]},
        )

    def test_move_source_is_proper_prefix_of_destination(self):
        raises_patch_error(
            {"a": {"b": 1}}, [{"op": "move", "from": "/a", "path": "/a/b"}]
        )

    def test_copy_source_is_proper_prefix_of_destination(self):
        # Only 'move' forbids this per RFC 6902; copy may copy into itself.
        self.assertEqual(
            apply_patch({"a": {"b": 1}}, [{"op": "copy", "from": "/a", "path": "/a/b"}]),
            {"a": {"b": {"b": 1}}},
        )

    def test_move_from_nonexistent(self):
        raises_patch_error({"a": 1}, [{"op": "move", "from": "/b", "path": "/c"}])

    def test_copy_from_nonexistent(self):
        raises_patch_error({"a": 1}, [{"op": "copy", "from": "/b", "path": "/c"}])

    def test_move_missing_from(self):
        raises_patch_error({"a": 1}, [{"op": "move", "path": "/b"}])

    def test_move_to_nonexistent_parent(self):
        raises_patch_error({"a": 1}, [{"op": "move", "from": "/a", "path": "/x/y"}])


class TestOpTests(unittest.TestCase):
    def test_passing_test(self):
        self.assertEqual(
            apply_patch(
                {"a": [1, {"b": 2}]},
                [{"op": "test", "path": "/a/1", "value": {"b": 2}}],
            ),
            {"a": [1, {"b": 2}]},
        )

    def test_failing_test(self):
        raises_patch_error({"a": 1}, [{"op": "test", "path": "/a", "value": 2}])

    def test_failing_test_on_whole_document(self):
        raises_patch_error({"a": 1}, [{"op": "test", "path": "", "value": {"a": 2}}])

    def test_passing_test_on_whole_document(self):
        self.assertEqual(
            apply_patch({"a": 1}, [{"op": "test", "path": "", "value": {"a": 1}}]),
            {"a": 1},
        )

    def test_test_nonexistent(self):
        raises_patch_error({"a": 1}, [{"op": "test", "path": "/b", "value": 1}])

    def test_none_false_zero_distinct(self):
        for mismatch in (
            (None, 0),
            (None, False),
            (False, 0),
            (False, []),
            (0, ""),
        ):
            doc = {"a": mismatch[0]}
            raises_patch_error(doc, [{"op": "test", "path": "/a", "value": mismatch[1]}])
            self.assertEqual(
                apply_patch(doc, [{"op": "test", "path": "/a", "value": mismatch[0]}]),
                doc,
            )

    def test_number_one_equals_float_one(self):
        self.assertEqual(
            apply_patch({"a": 1}, [{"op": "test", "path": "/a", "value": 1.0}]),
            {"a": 1},
        )

    def test_deep_value_equality(self):
        doc = {"a": {"b": [1, 2, {"c": 3}]}}
        self.assertEqual(
            apply_patch(doc, [{"op": "test", "path": "", "value": {"a": {"b": [1, 2, {"c": 3}]}}}]),
            doc,
        )
        raises_patch_error(
            doc, [{"op": "test", "path": "", "value": {"a": {"b": [1, 2, {"c": 4}]}}}]

        )


class PointerTests(unittest.TestCase):
    def test_unescape_tilde_and_slash(self):
        doc = {"a/b": 1, "c~d": 2, "": 3, "x": {"m/n": 4}}
        self.assertEqual(
            apply_patch(doc, [{"op": "test", "path": "/a~1b", "value": 1}]), doc
        )
        self.assertEqual(
            apply_patch(doc, [{"op": "test", "path": "/c~0d", "value": 2}]), doc
        )
        self.assertEqual(
            apply_patch(doc, [{"op": "test", "path": "/", "value": 3}]), doc
        )
        self.assertEqual(
            apply_patch(doc, [{"op": "test", "path": "/x/m~1n", "value": 4}]), doc
        )

    def test_add_with_unescaped_key(self):
        self.assertEqual(
            apply_patch({}, [{"op": "add", "path": "/a~1b~0c", "value": 1}]),
            {"a/b~c": 1},
        )

    def test_invalid_tilde_escape(self):
        raises_patch_error({"a2": 1}, [{"op": "test", "path": "/a~2", "value": 1}])
        raises_patch_error({"a": 1}, [{"op": "test", "path": "/a~", "value": 1}])

    def test_pointer_must_start_with_slash(self):
        raises_patch_error({"ab": 1}, [{"op": "test", "path": "ab", "value": 1}])

    def test_non_string_path(self):
        raises_patch_error({"a": 1}, [{"op": "test", "path": 0, "value": 1}])

    def test_empty_token_is_a_valid_key(self):
        self.assertEqual(
            apply_patch({"": 1}, [{"op": "test", "path": "/", "value": 1}]),
            {"": 1},
        )

    def test_array_index_pointer_against_object_is_a_key(self):
        # "0" as an object key is a plain string key, not an index.
        self.assertEqual(
            apply_patch({"0": 1}, [{"op": "test", "path": "/0", "value": 1}]),
            {"0": 1},
        )

    def test_leading_zero_index_against_object_is_a_key(self):
        self.assertEqual(
            apply_patch({"01": 1}, [{"op": "test", "path": "/01", "value": 1}]),
            {"01": 1},
        )


class StructureErrorTests(unittest.TestCase):
    def test_unknown_op(self):
        raises_patch_error({"a": 1}, [{"op": "increment", "path": "/a"}])

    def test_non_string_op(self):
        raises_patch_error({"a": 1}, [{"op": 1, "path": "/a"}])

    def test_missing_op(self):
        raises_patch_error({"a": 1}, [{"path": "/a"}])

    def test_non_object_operation(self):
        raises_patch_error({"a": 1}, ["replace"])

    def test_non_list_patch(self):
        raises_patch_error({"a": 1}, {"op": "replace", "path": "/a", "value": 2})

    def test_extra_members_ignored(self):
        self.assertEqual(
            apply_patch(
                {"a": 1},
                [{"op": "replace", "path": "/a", "value": 2, "extra": True}],
            ),
            {"a": 2},
        )


class SequenceAndImmutabilityTests(unittest.TestCase):
    def test_operations_apply_in_order(self):
        self.assertEqual(
            apply_patch(
                {"a": 1},
                [
                    {"op": "add", "path": "/b", "value": 2},
                    {"op": "add", "path": "/c", "value": 3},
                    {"op": "remove", "path": "/a"},
                ],
            ),
            {"b": 2, "c": 3},
        )

    def test_later_op_sees_earlier_ops(self):
        self.assertEqual(
            apply_patch(
                {},
                [
                    {"op": "add", "path": "/a", "value": {}},
                    {"op": "add", "path": "/a/b", "value": 1},
                ],
            ),
            {"a": {"b": 1}},
        )

    def test_error_aborts_leaving_doc_unmodified(self):
        doc = {"a": 1}
        before = copy.deepcopy(doc)
        patch = [
            {"op": "add", "path": "/b", "value": 2},
            {"op": "remove", "path": "/nonexistent"},
            {"op": "add", "path": "/c", "value": 3},
        ]
        with self.assertRaises(PatchError):
            apply_patch(doc, patch)
        self.assertEqual(doc, before)
        self.assertEqual(apply_patch(doc, []), {"a": 1})

    def test_doc_not_modified(self):
        doc = {"a": [1, {"b": 2}], "s": "x"}
        before = copy.deepcopy(doc)
        apply_patch(
            doc,
            [
                {"op": "add", "path": "/a/-", "value": 3},
                {"op": "replace", "path": "/a/1", "value": {"b": 9}},
                {"op": "remove", "path": "/s"},
            ],
        )
        self.assertEqual(doc, before)

    def test_patch_not_modified(self):
        patch = [
            {"op": "add", "path": "/b", "value": {"n": [1]}},
            {"op": "replace", "path": "/a", "value": [2]},
        ]
        before = copy.deepcopy(patch)
        apply_patch({"a": 1}, patch)
        self.assertEqual(patch, before)

    def test_result_shares_no_mutable_data_with_patch(self):
        value = {"n": [1, 2]}
        patch = [{"op": "add", "path": "/b", "value": value}]
        result = apply_patch({"a": 1}, patch)
        result["b"]["n"].append(3)
        result["b"]["x"] = "mutated"
        self.assertEqual(value, {"n": [1, 2]})
        self.assertEqual(patch[0]["value"], {"n": [1, 2]})

    def test_result_shares_no_mutable_data_with_doc(self):
        doc = {"a": [1, {"b": 2}]}
        result = apply_patch(doc, [])
        result["a"].append(3)
        result["a"][1]["b"] = 9
        self.assertEqual(doc, {"a": [1, {"b": 2}]})

    def test_shared_reference_in_patch_value_is_copied(self):
        shared = [1]
        patch = [
            {"op": "add", "path": "/x", "value": shared},
            {"op": "add", "path": "/y", "value": shared},
        ]
        result = apply_patch({}, patch)
        result["x"].append(2)
        self.assertEqual(result["y"], [1])


if __name__ == "__main__":
    unittest.main()
