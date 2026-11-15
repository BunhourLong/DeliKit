"""Held-out suite for the jsonpatch task. Each expectation cites RFC 6902 or RFC 6901."""
import copy
import unittest

from jsonpatch import PatchError, apply_patch


def run(doc, *ops):
    return apply_patch(doc, list(ops))


class HeldOut(unittest.TestCase):
    def fails(self, doc, *ops):
        before = copy.deepcopy(doc)
        with self.assertRaises(PatchError):
            apply_patch(doc, list(ops))
        self.assertEqual(doc, before)

    # RFC 6902 4.1 add
    def test_add_member_and_overwrite(self):
        self.assertEqual(run({"a": 1}, {"op": "add", "path": "/b", "value": [1]}), {"a": 1, "b": [1]})
        self.assertEqual(run({"a": 1}, {"op": "add", "path": "/a", "value": 2}), {"a": 2})

    def test_add_array_insert_shifts(self):
        self.assertEqual(run({"a": [1, 2, 3]}, {"op": "add", "path": "/a/1", "value": "x"}), {"a": [1, "x", 2, 3]})
        self.assertEqual(run([1, 2], {"op": "add", "path": "/0", "value": 0}), [0, 1, 2])

    def test_add_array_end(self):
        self.assertEqual(run({"a": [1]}, {"op": "add", "path": "/a/-", "value": 2}), {"a": [1, 2]})
        self.assertEqual(run({"a": [1]}, {"op": "add", "path": "/a/1", "value": 2}), {"a": [1, 2]})
        self.assertEqual(run({"a": []}, {"op": "add", "path": "/a/0", "value": 2}), {"a": [2]})

    def test_add_array_index_past_end_is_error(self):
        self.fails({"a": [1]}, {"op": "add", "path": "/a/2", "value": 2})

    def test_add_needs_existing_parent(self):
        self.fails({"a": {}}, {"op": "add", "path": "/a/b/c", "value": 1})
        self.fails({"a": 1}, {"op": "add", "path": "/a/b", "value": 1})

    def test_null_value_is_a_value(self):
        self.assertEqual(run({}, {"op": "add", "path": "/a", "value": None}), {"a": None})
        self.assertEqual(run({"a": None}, {"op": "test", "path": "/a", "value": None}), {"a": None})
        self.assertEqual(run({"a": 1}, {"op": "replace", "path": "/a", "value": None}), {"a": None})

    def test_missing_value_is_error(self):
        for op in ("add", "replace", "test"):
            with self.subTest(op=op):
                self.fails({"a": 1}, {"op": op, "path": "/a"})

    # 4.2 remove
    def test_remove(self):
        self.assertEqual(run({"a": 1, "b": 2}, {"op": "remove", "path": "/a"}), {"b": 2})
        self.assertEqual(run([1, 2, 3], {"op": "remove", "path": "/0"}), [2, 3])

    def test_remove_missing_is_error(self):
        self.fails({"a": 1}, {"op": "remove", "path": "/b"})
        self.fails({"a": [1]}, {"op": "remove", "path": "/a/1"})

    # 4.3 replace
    def test_replace(self):
        self.assertEqual(run({"a": [1, 2]}, {"op": "replace", "path": "/a/1", "value": {"x": 1}}), {"a": [1, {"x": 1}]})

    def test_replace_missing_is_error(self):
        self.fails({"a": 1}, {"op": "replace", "path": "/b", "value": 1})
        self.fails({"a": [1]}, {"op": "replace", "path": "/a/1", "value": 1})

    def test_whole_document(self):
        self.assertEqual(run({"a": 1}, {"op": "replace", "path": "", "value": [1]}), [1])
        self.assertEqual(run({"a": 1}, {"op": "add", "path": "", "value": "x"}), "x")
        self.assertEqual(run({"a": 1}, {"op": "test", "path": "", "value": {"a": 1}}), {"a": 1})

    # 4.4 move
    def test_move(self):
        self.assertEqual(run({"a": {"b": 1}, "c": {}}, {"op": "move", "from": "/a/b", "path": "/c/d"}), {"a": {}, "c": {"d": 1}})
        doc = {"foo": ["all", "grass", "cows", "eat"]}
        self.assertEqual(run(doc, {"op": "move", "from": "/foo/1", "path": "/foo/3"}), {"foo": ["all", "cows", "eat", "grass"]})

    def test_move_to_same_place(self):
        self.assertEqual(run({"a": [1, 2]}, {"op": "move", "from": "/a/0", "path": "/a/0"}), {"a": [1, 2]})

    def test_move_into_own_child_is_error(self):
        self.fails({"a": {"b": {}}}, {"op": "move", "from": "/a", "path": "/a/b/c"})

    def test_move_to_name_sharing_a_prefix(self):
        self.assertEqual(run({"a": 1}, {"op": "move", "from": "/a", "path": "/ab"}), {"ab": 1})

    def test_move_or_copy_from_missing_is_error(self):
        self.fails({"a": 1}, {"op": "move", "from": "/b", "path": "/c"})
        self.fails({"a": 1}, {"op": "copy", "from": "/b", "path": "/c"})

    # 4.5 copy
    def test_copy_is_independent(self):
        out = run({"a": {"x": [1]}},
                  {"op": "copy", "from": "/a", "path": "/b"},
                  {"op": "add", "path": "/b/x/-", "value": 2})
        self.assertEqual(out, {"a": {"x": [1]}, "b": {"x": [1, 2]}})

    # 4.6 test
    def test_test_compares_deeply(self):
        doc = {"a": {"x": [1, {"y": None}], "z": "s"}}
        self.assertEqual(run(doc, {"op": "test", "path": "/a", "value": {"z": "s", "x": [1, {"y": None}]}}), doc)
        self.fails(doc, {"op": "test", "path": "/a/x", "value": [{"y": None}, 1]})
        self.fails(doc, {"op": "test", "path": "/a/z", "value": "S"})
        self.fails(doc, {"op": "test", "path": "/a/missing", "value": None})

    def test_test_numbers_equal_by_value(self):
        self.assertEqual(run({"a": 1}, {"op": "test", "path": "/a", "value": 1.0}), {"a": 1})
        self.assertEqual(run({"a": [2.0]}, {"op": "test", "path": "/a", "value": [2]}), {"a": [2.0]})

    def test_test_types_must_match(self):
        self.fails({"a": True}, {"op": "test", "path": "/a", "value": 1})
        self.fails({"a": 0}, {"op": "test", "path": "/a", "value": False})
        self.fails({"a": [1]}, {"op": "test", "path": "/a", "value": [True]})
        self.fails({"a": {"b": 0.0}}, {"op": "test", "path": "/a", "value": {"b": False}})
        self.fails({"a": 1}, {"op": "test", "path": "/a", "value": "1"})

    # RFC 6901
    def test_pointer_escapes(self):
        doc = {"a/b": 1, "m~n": 2, "~1": 3}
        self.assertEqual(run(doc, {"op": "replace", "path": "/a~1b", "value": 10})["a/b"], 10)
        self.assertEqual(run(doc, {"op": "replace", "path": "/m~0n", "value": 20})["m~n"], 20)
        self.assertEqual(run(doc, {"op": "replace", "path": "/~01", "value": 30})["~1"], 30)

    def test_empty_and_numeric_member_names(self):
        self.assertEqual(run({"": 1}, {"op": "replace", "path": "/", "value": 2}), {"": 2})
        self.assertEqual(run({"0": "a"}, {"op": "replace", "path": "/0", "value": "b"}), {"0": "b"})
        self.assertEqual(run({}, {"op": "add", "path": "/01", "value": 1}), {"01": 1})
        self.assertEqual(run({}, {"op": "add", "path": "/-", "value": 1}), {"-": 1})

    def test_array_index_syntax(self):
        for token in ("01", "-1", "1.0", "x", " 1", "+1", "", "١"):
            with self.subTest(token=token):
                self.fails({"a": [1, 2, 3]}, {"op": "replace", "path": "/a/" + token, "value": 0})
                self.fails({"a": [1, 2, 3]}, {"op": "add", "path": "/a/" + token, "value": 0})

    def test_dash_names_no_existing_element(self):
        self.fails({"a": [1]}, {"op": "remove", "path": "/a/-"})
        self.fails({"a": [1]}, {"op": "replace", "path": "/a/-", "value": 2})
        self.fails({"a": [1]}, {"op": "test", "path": "/a/-", "value": 1})
        self.fails({"a": [1]}, {"op": "copy", "from": "/a/-", "path": "/b"})

    def test_pointer_must_start_with_slash(self):
        self.fails({"a": 1}, {"op": "replace", "path": "a", "value": 2})
        self.fails({"a": 1}, {"op": "copy", "from": "a", "path": "/b"})

    # RFC 6902 4 and 5
    def test_bad_operations(self):
        self.fails({"a": 1}, {"op": "merge", "path": "/a", "value": 2})
        self.fails({"a": 1}, {"path": "/a", "value": 2})
        self.fails({"a": 1}, {"op": "remove"})
        self.fails({"a": 1}, {"op": "move", "path": "/b"})
        self.fails({"a": 1}, {"op": "copy", "path": "/b"})

    def test_unknown_members_are_ignored(self):
        self.assertEqual(run({}, {"op": "add", "path": "/a", "value": 1, "note": "x"}), {"a": 1})
        self.assertEqual(run({"a": 1}, {"op": "remove", "path": "/a", "value": 9, "from": "/zzz"}), {})

    def test_operations_apply_in_order(self):
        out = run({"a": [1]},
                  {"op": "add", "path": "/b", "value": {}},
                  {"op": "move", "from": "/a", "path": "/b/c"},
                  {"op": "test", "path": "/b/c/0", "value": 1},
                  {"op": "add", "path": "/b/c/-", "value": 2})
        self.assertEqual(out, {"b": {"c": [1, 2]}})

    def test_all_or_nothing(self):
        self.fails({"a": [1], "b": {"c": 1}},
                   {"op": "add", "path": "/a/-", "value": 2},
                   {"op": "remove", "path": "/b/c"},
                   {"op": "test", "path": "/a/0", "value": 99})

    # task text
    def test_inputs_are_not_modified(self):
        doc = {"a": [1, {"k": 1}], "b": {"c": 2}}
        patch = [{"op": "add", "path": "/n", "value": {"list": []}},
                 {"op": "add", "path": "/n/list/-", "value": 1},
                 {"op": "remove", "path": "/a/1/k"},
                 {"op": "move", "from": "/b", "path": "/a/0"}]
        doc_before, patch_before = copy.deepcopy(doc), copy.deepcopy(patch)
        out = apply_patch(doc, patch)
        self.assertEqual(out, {"a": [{"c": 2}, 1, {}], "n": {"list": [1]}})
        self.assertEqual(doc, doc_before)
        self.assertEqual(patch, patch_before)

    def test_result_shares_nothing_with_patch(self):
        patch = [{"op": "add", "path": "/n", "value": {"list": []}},
                 {"op": "replace", "path": "/r", "value": [0]}]
        out = apply_patch({"r": 1}, patch)
        out["n"]["list"].append(1)
        out["r"].append(1)
        self.assertEqual(patch[0]["value"], {"list": []})
        self.assertEqual(patch[1]["value"], [0])

    def test_empty_patch_returns_equal_document(self):
        doc = {"a": [1]}
        self.assertEqual(apply_patch(doc, []), {"a": [1]})

    def test_error_type(self):
        self.assertTrue(issubclass(PatchError, ValueError))
