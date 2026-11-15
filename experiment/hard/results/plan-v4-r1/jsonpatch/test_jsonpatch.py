"""Tests for the RFC 6902 JSON Patch implementation."""

import copy
import unittest

from jsonpatch import PatchError, apply_patch


def applied(doc, patch):
    return apply_patch(copy.deepcopy(doc), patch)


class AddTests(unittest.TestCase):
    def test_add_new_object_member(self):
        self.assertEqual(applied({"a": 1}, [{"op": "add", "path": "/b", "value": 2}]),
                         {"a": 1, "b": 2})

    def test_add_replaces_existing_member_value(self):
        self.assertEqual(applied({"a": 1}, [{"op": "add", "path": "/a", "value": 9}]),
                         {"a": 9})

    def test_add_nested(self):
        patch = [{"op": "add", "path": "/a/b", "value": [1]}]
        self.assertEqual(applied({"a": {}}, patch), {"a": {"b": [1]}})

    def test_add_append_with_dash(self):
        self.assertEqual(applied({"a": [1]}, [{"op": "add", "path": "/a/-", "value": 2}]),
                         {"a": [1, 2]})

    def test_add_insert_at_index(self):
        self.assertEqual(applied([[1, 3]], [{"op": "add", "path": "/0/1", "value": 2}]),
                         [[1, 2, 3]])

    def test_add_index_equal_length_appends(self):
        self.assertEqual(applied({"a": [1]}, [{"op": "add", "path": "/a/1", "value": 2}]),
                         {"a": [1, 2]})

    def test_add_index_out_of_bounds(self):
        with self.assertRaises(PatchError):
            applied({"a": [1]}, [{"op": "add", "path": "/a/2", "value": 2}])

    def test_add_dash_to_object_creates_dash_key(self):
        self.assertEqual(applied({}, [{"op": "add", "path": "/-", "value": 1}]),
                         {"-": 1})

    def test_add_missing_value(self):
        with self.assertRaises(PatchError):
            applied({}, [{"op": "add", "path": "/a"}])

    def test_add_through_missing_intermediate(self):
        with self.assertRaises(PatchError):
            applied({}, [{"op": "add", "path": "/a/b", "value": 1}])

    def test_add_whole_document_replaces_root(self):
        # RFC 6902 A.14 "Adding a Value to the Root"
        self.assertEqual(applied({"b": 2}, [{"op": "add", "path": "", "value": {"a": 1}}]),
                         {"a": 1})

    def test_add_to_scalar_is_error(self):
        with self.assertRaises(PatchError):
            applied({"a": 1}, [{"op": "add", "path": "/a/x", "value": 2}])


class ReplaceTests(unittest.TestCase):
    def test_replace_object_member(self):
        self.assertEqual(applied({"a": 1}, [{"op": "replace", "path": "/a", "value": 2}]),
                         {"a": 2})

    def test_replace_array_element(self):
        self.assertEqual(applied({"a": [1, 2]}, [{"op": "replace", "path": "/a/0", "value": 9}]),
                         {"a": [9, 2]})

    def test_replace_missing_is_error(self):
        with self.assertRaises(PatchError):
            applied({"a": 1}, [{"op": "replace", "path": "/b", "value": 2}])

    def test_replace_out_of_bounds_is_error(self):
        with self.assertRaises(PatchError):
            applied({"a": [1]}, [{"op": "replace", "path": "/a/1", "value": 2}])

    def test_replace_dash_is_error(self):
        with self.assertRaises(PatchError):
            applied({"a": [1]}, [{"op": "replace", "path": "/a/-", "value": 2}])

    def test_replace_missing_value_is_error(self):
        with self.assertRaises(PatchError):
            applied({"a": 1}, [{"op": "replace", "path": "/a"}])

    def test_replace_with_null(self):
        self.assertEqual(applied({"a": 1}, [{"op": "replace", "path": "/a", "value": None}]),
                         {"a": None})


class RemoveTests(unittest.TestCase):
    def test_remove_object_member(self):
        self.assertEqual(applied({"a": 1, "b": 2}, [{"op": "remove", "path": "/a"}]),
                         {"b": 2})

    def test_remove_array_element(self):
        self.assertEqual(applied({"a": [1, 2, 3]}, [{"op": "remove", "path": "/a/1"}]),
                         {"a": [1, 3]})

    def test_remove_missing_is_error(self):
        with self.assertRaises(PatchError):
            applied({"a": 1}, [{"op": "remove", "path": "/b"}])

    def test_remove_out_of_bounds_is_error(self):
        with self.assertRaises(PatchError):
            applied({"a": [1]}, [{"op": "remove", "path": "/a/1"}])

    def test_remove_dash_is_error(self):
        with self.assertRaises(PatchError):
            applied({"a": [1]}, [{"op": "remove", "path": "/a/-"}])

    def test_remove_whole_document_is_error(self):
        with self.assertRaises(PatchError):
            applied({"a": 1}, [{"op": "remove", "path": ""}])


class MoveTests(unittest.TestCase):
    def test_move_object_member(self):
        patch = [{"op": "move", "from": "/a", "path": "/b"}]
        self.assertEqual(applied({"a": 1, "c": 3}, patch), {"b": 1, "c": 3})

    def test_move_array_element(self):
        patch = [{"op": "move", "from": "/a/0", "path": "/a/1"}]
        self.assertEqual(applied({"a": [1, 2, 3]}, patch), {"a": [2, 1, 3]})

    def test_move_to_end(self):
        patch = [{"op": "move", "from": "/a/0", "path": "/a/2"}]
        self.assertEqual(applied({"a": [1, 2, 3]}, patch), {"a": [2, 3, 1]})

    def test_move_append_with_dash(self):
        patch = [{"op": "move", "from": "/a/0", "path": "/a/-"}]
        self.assertEqual(applied({"a": [1, 2]}, patch), {"a": [2, 1]})

    def test_move_same_location_is_noop(self):
        patch = [{"op": "move", "from": "/a", "path": "/a"}]
        self.assertEqual(applied({"a": 1, "b": 2}, patch), {"a": 1, "b": 2})
        result = applied({"a": 1, "b": 2}, patch)
        self.assertEqual(list(result), ["a", "b"])  # member order preserved

    def test_move_same_array_index_is_noop(self):
        patch = [{"op": "move", "from": "/a/1", "path": "/a/1"}]
        self.assertEqual(applied({"a": [1, 2, 3]}, patch), {"a": [1, 2, 3]})

    def test_move_into_own_descendant_is_error(self):
        patch = [{"op": "move", "from": "/a", "path": "/a/b"}]
        with self.assertRaises(PatchError):
            applied({"a": {}}, patch)

    def test_move_source_missing_is_error(self):
        patch = [{"op": "move", "from": "/x", "path": "/y"}]
        with self.assertRaises(PatchError):
            applied({"a": 1}, patch)

    def test_move_missing_from_field_is_error(self):
        with self.assertRaises(PatchError):
            applied({"a": 1}, [{"op": "move", "path": "/b"}])

    def test_move_up_the_tree(self):
        patch = [{"op": "move", "from": "/a/b", "path": "/a"}]
        self.assertEqual(applied({"a": {"b": 1}}, patch), {"a": 1})

    def test_move_resolves_destination_after_removal(self):
        # RFC 6902 4.4: the add's path is resolved against the post-removal
        # document (independent-review reproduction 1).
        patch = [{"op": "move", "from": "/a/0", "path": "/a/1/0"}]
        self.assertEqual(applied({"a": [1, [2], [3]]}, patch), {"a": [[2], [1, 3]]})

    def test_move_destination_missing_after_removal(self):
        # After removing /0 the document is [[1, 2]]; /1 does not exist.
        patch = [{"op": "move", "from": "/0", "path": "/1/0"}]
        with self.assertRaises(PatchError):
            applied([9, [1, 2]], patch)

    def test_move_destination_appears_after_removal(self):
        # After removing /0 the document is [[], {}]; /1/1 is a new dict key.
        patch = [{"op": "move", "from": "/0", "path": "/1/1"}]
        self.assertEqual(applied([{"m": 1}, [], {}], patch), [[], {"1": {"m": 1}}])

    def test_move_doc_unmodified_when_destination_invalid_after_removal(self):
        doc = [9, [1, 2]]
        patch = [{"op": "move", "from": "/0", "path": "/1/0"}]
        with self.assertRaises(PatchError):
            apply_patch(doc, patch)
        self.assertEqual(doc, [9, [1, 2]])

    def test_move_of_nested_value(self):
        patch = [{"op": "move", "from": "/a/0", "path": "/b"}]
        self.assertEqual(applied({"a": [{"x": 1}]}, patch), {"a": [], "b": {"x": 1}})


class CopyTests(unittest.TestCase):
    def test_copy_object_member(self):
        patch = [{"op": "copy", "from": "/a", "path": "/b"}]
        self.assertEqual(applied({"a": 1}, patch), {"a": 1, "b": 1})

    def test_copy_is_deep(self):
        patch = [{"op": "copy", "from": "/a", "path": "/b"}]
        result = applied({"a": {"x": [1]}}, patch)
        result["b"]["x"].append(2)
        self.assertEqual(result["a"], {"x": [1]})

    def test_copy_from_missing_is_error(self):
        patch = [{"op": "copy", "from": "/x", "path": "/b"}]
        with self.assertRaises(PatchError):
            applied({"a": 1}, patch)

    def test_copy_whole_document(self):
        patch = [{"op": "copy", "from": "", "path": "/copy"}]
        self.assertEqual(applied({"a": 1}, patch), {"a": 1, "copy": {"a": 1}})

    def test_copy_missing_from_field_is_error(self):
        with self.assertRaises(PatchError):
            applied({"a": 1}, [{"op": "copy", "path": "/b"}])

    def test_copy_into_own_descendant_is_allowed(self):
        patch = [{"op": "copy", "from": "/a", "path": "/a/b"}]
        self.assertEqual(applied({"a": {"x": 1}}, patch), {"a": {"x": 1, "b": {"x": 1}}})


class PointerTests(unittest.TestCase):
    def test_unescape_tilde_one_and_zero(self):
        patch = [{"op": "add", "path": "/a~1b", "value": 1},
                 {"op": "add", "path": "/c~0d", "value": 2}]
        self.assertEqual(applied({}, patch), {"a/b": 1, "c~d": 2})

    def test_unescape_combined(self):
        patch = [{"op": "add", "path": "/a~1b~0c", "value": 1}]
        self.assertEqual(applied({}, patch), {"a/b~c": 1})

    def test_tilde_not_followed_by_0_or_1_is_error(self):
        with self.assertRaises(PatchError):
            applied({}, [{"op": "add", "path": "/a~2", "value": 1}])

    def test_trailing_tilde_is_error(self):
        with self.assertRaises(PatchError):
            applied({}, [{"op": "add", "path": "/a~", "value": 1}])

    def test_pointer_without_leading_slash_is_error(self):
        for bad in ("a", "a/b", "abc"):
            with self.assertRaises(PatchError):
                applied({}, [{"op": "add", "path": bad, "value": 1}])

    def test_empty_token_is_dict_key(self):
        patch = [{"op": "add", "path": "/", "value": 1}]
        self.assertEqual(applied({}, patch), {"": 1})

    def test_empty_token_on_array_is_error(self):
        with self.assertRaises(PatchError):
            applied({"a": [1]}, [{"op": "add", "path": "/a/", "value": 1}])

    def test_leading_zero_index_is_error(self):
        with self.assertRaises(PatchError):
            applied({"a": [1, 2]}, [{"op": "remove", "path": "/a/01"}])

    def test_leading_zero_index_is_valid_dict_key(self):
        patch = [{"op": "replace", "path": "/01", "value": 2}]
        self.assertEqual(applied({"01": 1}, patch), {"01": 2})

    def test_non_numeric_array_token_is_error(self):
        with self.assertRaises(PatchError):
            applied({"a": [1]}, [{"op": "remove", "path": "/a/x"}])

    def test_index_zero_is_valid(self):
        self.assertEqual(applied({"a": [1, 2]}, [{"op": "remove", "path": "/a/0"}]),
                         {"a": [2]})

    def test_over_long_index_raises_patch_error(self):
        # CPython >= 3.11 caps int() string conversion at ~4300 digits;
        # an over-long index must raise PatchError on every interpreter.
        # (On < 3.11 the huge index parses and then fails as out of bounds.)
        long_index = "9" * 4301
        with self.assertRaises(PatchError):
            applied({"a": [1]}, [{"op": "remove", "path": "/a/" + long_index}])
        with self.assertRaises(PatchError):
            applied({"a": [1]}, [{"op": "add", "path": "/a/" + long_index, "value": 0}])
        with self.assertRaises(PatchError):
            applied({"a": [1]}, [{"op": "move", "from": "/a/" + long_index, "path": "/b"}])


class TestOperationTests(unittest.TestCase):
    def test_test_success(self):
        result = applied({"a": 1}, [{"op": "test", "path": "/a", "value": 1}])
        self.assertEqual(result, {"a": 1})

    def test_test_failure(self):
        with self.assertRaises(PatchError):
            applied({"a": 1}, [{"op": "test", "path": "/a", "value": 2}])

    def test_test_missing_location_is_error(self):
        with self.assertRaises(PatchError):
            applied({"a": 1}, [{"op": "test", "path": "/b", "value": 1}])

    def test_test_nested_equality(self):
        value = {"x": [1, {"y": None}], "z": "s"}
        result = applied({"a": value}, [{"op": "test", "path": "/a", "value": value}])
        self.assertEqual(result, {"a": value})

    def test_test_nested_inequality(self):
        with self.assertRaises(PatchError):
            applied({"a": {"x": [1, 2]}}, [{"op": "test", "path": "/a", "value": {"x": [1, 3]}}])

    def test_test_key_order_irrelevant(self):
        result = applied({"a": {"x": 1, "y": 2}},
                         [{"op": "test", "path": "/a", "value": {"y": 2, "x": 1}}])
        self.assertEqual(result, {"a": {"x": 1, "y": 2}})

    def test_test_missing_key_is_inequality(self):
        with self.assertRaises(PatchError):
            applied({"a": {"x": 1}}, [{"op": "test", "path": "/a", "value": {"x": 1, "y": 2}}])

    def test_test_int_and_float_equal(self):
        result = applied({"a": 1}, [{"op": "test", "path": "/a", "value": 1.0}])
        self.assertEqual(result, {"a": 1})

    def test_test_bool_and_int_distinct(self):
        with self.assertRaises(PatchError):
            applied({"a": True}, [{"op": "test", "path": "/a", "value": 1}])
        with self.assertRaises(PatchError):
            applied({"a": 1}, [{"op": "test", "path": "/a", "value": True}])

    def test_test_bool_true(self):
        result = applied({"a": True}, [{"op": "test", "path": "/a", "value": True}])
        self.assertEqual(result, {"a": True})

    def test_test_null(self):
        result = applied({"a": None}, [{"op": "test", "path": "/a", "value": None}])
        self.assertEqual(result, {"a": None})

    def test_test_whole_document_empty_pointer(self):
        result = applied({"a": [1]}, [{"op": "test", "path": "", "value": {"a": [1]}}])
        self.assertEqual(result, {"a": [1]})

    def test_test_whole_document_mismatch(self):
        with self.assertRaises(PatchError):
            applied({"a": [1]}, [{"op": "test", "path": "", "value": {"a": [2]}}])

    def test_test_missing_value_is_error(self):
        with self.assertRaises(PatchError):
            applied({"a": 1}, [{"op": "test", "path": "/a"}])


class PatchValidationTests(unittest.TestCase):
    def test_patch_not_a_list(self):
        for bad in ({}, "x", 5, None):
            with self.assertRaises(PatchError):
                apply_patch({}, bad)

    def test_operation_not_an_object(self):
        for bad in ("x", 5, None, [1]):
            with self.assertRaises(PatchError):
                applied({}, [bad])

    def test_missing_op(self):
        with self.assertRaises(PatchError):
            applied({}, [{"path": "/a", "value": 1}])

    def test_op_not_a_string(self):
        with self.assertRaises(PatchError):
            applied({}, [{"op": 5, "path": "/a", "value": 1}])

    def test_unknown_op(self):
        with self.assertRaises(PatchError):
            applied({}, [{"op": "invalid", "path": "/a", "value": 1}])

    def test_missing_path(self):
        with self.assertRaises(PatchError):
            applied({}, [{"op": "add", "value": 1}])

    def test_path_not_a_string(self):
        with self.assertRaises(PatchError):
            applied({}, [{"op": "add", "path": 0, "value": 1}])

    def test_from_not_a_string(self):
        with self.assertRaises(PatchError):
            applied({"a": 1}, [{"op": "copy", "from": 5, "path": "/b"}])

    def test_empty_patch_returns_equal_doc(self):
        self.assertEqual(applied({"a": [1, 2]}, []), {"a": [1, 2]})


class ImmutabilityTests(unittest.TestCase):
    def setUp(self):
        self.doc = {"a": 1, "b": {"c": [1, 2, {"d": 3}]}, "e": [[1], [2]]}
        self.snapshot = copy.deepcopy(self.doc)

    def assert_doc_unchanged(self):
        self.assertEqual(self.doc, self.snapshot)

    def test_doc_unmodified_after_success(self):
        result = apply_patch(self.doc, [{"op": "replace", "path": "/a", "value": 9}])
        self.assertEqual(result["a"], 9)
        self.assert_doc_unchanged()

    def test_doc_unmodified_after_error(self):
        patch = [{"op": "add", "path": "/x", "value": 1},
                 {"op": "remove", "path": "/missing"}]
        with self.assertRaises(PatchError):
            apply_patch(self.doc, patch)
        self.assert_doc_unchanged()

    def test_doc_unmodified_after_error_midway_through_mutation(self):
        patch = [{"op": "add", "path": "/b/new", "value": 1},
                 {"op": "test", "path": "/a", "value": 2}]
        with self.assertRaises(PatchError):
            apply_patch(self.doc, patch)
        self.assert_doc_unchanged()

    def test_result_shares_nothing_with_doc(self):
        result = apply_patch(self.doc, [{"op": "replace", "path": "/a", "value": 9}])
        result["b"]["c"][2]["d"] = 99
        result["e"][0].append(7)
        self.assert_doc_unchanged()

    def test_result_shares_nothing_with_patch(self):
        value = {"x": [1, 2]}
        patch = [{"op": "add", "path": "/f", "value": value}]
        patch_snapshot = copy.deepcopy(patch)
        result = apply_patch(self.doc, patch)
        result["f"]["x"].append(3)
        self.assertEqual(patch, patch_snapshot)
        self.assertEqual(value, {"x": [1, 2]})

    def test_patch_unmodified_after_success(self):
        patch = [{"op": "add", "path": "/f", "value": {"x": [1]}},
                 {"op": "copy", "from": "/f", "path": "/g"},
                 {"op": "test", "path": "/a", "value": 1}]
        patch_snapshot = copy.deepcopy(patch)
        apply_patch(self.doc, patch)
        self.assertEqual(patch, patch_snapshot)

    def test_patch_unmodified_after_error(self):
        patch = [{"op": "add", "path": "/f", "value": {"x": [1]}},
                 {"op": "remove", "path": "/nope"}]
        patch_snapshot = copy.deepcopy(patch)
        with self.assertRaises(PatchError):
            apply_patch(self.doc, patch)
        self.assertEqual(patch, patch_snapshot)

    def test_result_independent_of_doc_for_copied_structures(self):
        result = apply_patch(self.doc, [{"op": "test", "path": "/a", "value": 1}])
        result["b"]["c"][2]["d"] = 99
        self.assert_doc_unchanged()

    def test_added_container_is_independent(self):
        result = apply_patch(self.doc, [{"op": "add", "path": "/n", "value": {"deep": [0]}}])
        result["n"]["deep"].append(1)
        self.assertEqual(self.doc.get("n"), None)


class RootOperationTests(unittest.TestCase):
    """Regression tests for operations targeting the whole document ('')."""

    def test_add_at_root_rfc6902_a14(self):
        patch = [{"op": "add", "path": "", "value": {"baz": "qux"}}]
        self.assertEqual(applied({"foo": "bar"}, patch), {"baz": "qux"})

    def test_add_at_root_scalar(self):
        self.assertEqual(applied({"b": 2}, [{"op": "add", "path": "", "value": 5}]), 5)

    def test_add_at_root_null(self):
        self.assertIsNone(applied({"b": 2}, [{"op": "add", "path": "", "value": None}]))

    def test_add_at_root_array(self):
        self.assertEqual(applied({"b": 2}, [{"op": "add", "path": "", "value": [1]}]), [1])

    def test_replace_at_root(self):
        patch = [{"op": "replace", "path": "", "value": {"c": 3}}]
        self.assertEqual(applied({"b": 2}, patch), {"c": 3})

    def test_remove_at_root_is_error(self):
        with self.assertRaises(PatchError):
            applied({"b": 2}, [{"op": "remove", "path": ""}])

    def test_copy_to_root(self):
        patch = [{"op": "copy", "from": "/b", "path": ""}]
        self.assertEqual(applied({"b": {"x": 1}}, patch), {"x": 1})

    def test_copy_whole_document_to_root(self):
        patch = [{"op": "copy", "from": "", "path": ""}]
        self.assertEqual(applied({"b": 2}, patch), {"b": 2})

    def test_copy_to_root_missing_source_is_error(self):
        with self.assertRaises(PatchError):
            applied({"b": 2}, [{"op": "copy", "from": "/nope", "path": ""}])

    def test_move_to_root(self):
        patch = [{"op": "move", "from": "/b", "path": ""}]
        self.assertEqual(applied({"b": {"x": 1}, "keep": 0}, patch), {"x": 1})

    def test_move_whole_document_to_root_is_noop(self):
        patch = [{"op": "move", "from": "", "path": ""}]
        self.assertEqual(applied({"b": 2}, patch), {"b": 2})

    def test_move_from_root_to_member_is_error(self):
        with self.assertRaises(PatchError):
            applied({"b": 2}, [{"op": "move", "from": "", "path": "/x"}])

    def test_root_replacement_shares_nothing_with_patch(self):
        value = {"x": [1]}
        patch = [{"op": "add", "path": "", "value": value}]
        result = apply_patch({"b": 2}, patch)
        result["x"].append(2)
        self.assertEqual(value, {"x": [1]})

    def test_doc_unmodified_after_root_replacement(self):
        doc = {"b": {"deep": [1]}}
        result = apply_patch(doc, [{"op": "add", "path": "", "value": {"n": 1}}])
        self.assertEqual(result, {"n": 1})
        self.assertEqual(doc, {"b": {"deep": [1]}})
        result["n"] = 9
        self.assertEqual(doc, {"b": {"deep": [1]}})

    def test_sequential_root_replacement_then_add(self):
        patch = [{"op": "add", "path": "", "value": {"a": 1}},
                 {"op": "add", "path": "/b", "value": 2}]
        self.assertEqual(applied({"old": 0}, patch), {"a": 1, "b": 2})

    def test_root_replacement_mid_patch_then_error(self):
        doc = {"b": 2}
        patch = [{"op": "add", "path": "", "value": {"a": 1}},
                 {"op": "remove", "path": "/missing"}]
        with self.assertRaises(PatchError):
            apply_patch(doc, patch)
        self.assertEqual(doc, {"b": 2})


def _deep_doc(depth):
    """Build a `depth`-levels-deep document iteratively (no recursion)."""
    node = None
    for _ in range(depth):
        node = {"v": node}
    return node


class DeepNestingTests(unittest.TestCase):
    """Pathologically deep but valid JSON must fail as PatchError,
    never as an uncaught RecursionError."""

    def test_deep_document_deepcopy(self):
        with self.assertRaises(PatchError):
            apply_patch(_deep_doc(5000), [])

    def test_deep_patch_value(self):
        with self.assertRaises(PatchError):
            apply_patch({}, [{"op": "add", "path": "/x", "value": _deep_doc(5000)}])

    def test_deep_test_comparison(self):
        from jsonpatch import _json_equal
        with self.assertRaises(PatchError):
            _json_equal(_deep_doc(5000), _deep_doc(5000))

    def test_moderate_depth_still_works(self):
        doc = _deep_doc(50)
        self.assertEqual(apply_patch(doc, [{"op": "test", "path": "", "value": doc}]),
                         doc)


class SequentialTests(unittest.TestCase):
    def test_ops_see_previous_results(self):
        patch = [{"op": "add", "path": "/a", "value": [1]},
                 {"op": "add", "path": "/a/-", "value": 2},
                 {"op": "move", "from": "/a/0", "path": "/a/-"},
                 {"op": "remove", "path": "/a/0"}]
        self.assertEqual(applied({}, patch), {"a": [1]})

    def test_rfc6902_example_a13_move(self):
        doc = {"foo": ["all", "grass", "cows", "eat"]}
        patch = [{"op": "move", "from": "/foo/1", "path": "/foo/3"}]
        self.assertEqual(applied(doc, patch), {"foo": ["all", "cows", "eat", "grass"]})

    def test_rfc6902_example_a12_copy(self):
        doc = {"foo": {"bar": "a"}, "huey": "b"}
        patch = [{"op": "copy", "from": "/foo/bar", "path": "/huey"}]
        self.assertEqual(applied(doc, patch), {"foo": {"bar": "a"}, "huey": "a"})

    def test_rfc6902_example_a10_test(self):
        doc = {"baz": "qux", "foo": ["a", 2, "c"]}
        patch = [{"op": "test", "path": "/baz", "value": "qux"},
                 {"op": "test", "path": "/foo/1", "value": 2}]
        self.assertEqual(applied(doc, patch), doc)

    def test_rfc6902_example_a9_add_to_missing_array_is_error(self):
        with self.assertRaises(PatchError):
            applied({"foo": "bar"}, [{"op": "add", "path": "/baz/bat", "value": "qux"}])


if __name__ == "__main__":
    unittest.main()
