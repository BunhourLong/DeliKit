"""Tests for apply_patch: RFC 6902 semantics with RFC 6901 pointers."""

import copy
import unittest

from jsonpatch import PatchError, apply_patch


def OP(name, path, **kw):
    op = {"op": name, "path": path}
    op.update(kw)
    return op


OK_CASES = [
    # Pointer grammar / decoding
    ({"a": 1}, [OP("test", "", value={"a": 1})], {"a": 1}),
    ({"": 1}, [OP("test", "/", value=1)], {"": 1}),
    ({"a": {"": 1}}, [OP("test", "/a/", value=1)], {"a": {"": 1}}),
    ({"~1": 1}, [OP("test", "/~01", value=1)], {"~1": 1}),
    ({"~0": 1}, [OP("test", "/~00", value=1)], {"~0": 1}),
    ({"~": 1}, [OP("test", "/~0", value=1)], {"~": 1}),
    # add
    ({"a": {"x": 1}}, [OP("add", "/a", value={"y": 2})], {"a": {"y": 2}}),
    ({"a": [1, 2, 3]}, [OP("add", "/a/1", value=9)], {"a": [1, 9, 2, 3]}),
    ([1, 2], [OP("add", "/2", value=3)], [1, 2, 3]),
    ([1, 2], [OP("add", "/-", value=3)], [1, 2, 3]),
    ([], [OP("add", "/-", value="v")], ["v"]),
    ({"a": 1}, [OP("add", "/-", value="v")], {"a": 1, "-": "v"}),
    ({"x": 1}, [OP("add", "/0", value="v")], {"x": 1, "0": "v"}),
    (5, [OP("add", "", value=7)], 7),
    ({"a": 1}, [OP("add", "", value=[1])], [1]),
    ({}, [OP("add", "/a", value=None)], {"a": None}),
    # remove / replace
    ([1, 2, 3], [OP("remove", "/1")], [1, 3]),
    ({"a": 1}, [OP("replace", "", value=9)], 9),
    (1, [OP("replace", "", value=2)], 2),
    ({"a": {"x": 1}}, [OP("replace", "/a", value={"y": 2})], {"a": {"y": 2}}),
    ({"": 1}, [OP("remove", "/")], {}),
    ({"a": {"": 1}}, [OP("remove", "/a/")], {"a": {}}),
    # NOTE: the task list had ({"a":1}, remove "/-") -> {}, which contradicts
    # R3 (missing dict key -> error); "-" on a dict is the literal key "-".
    # Corrected variants below; the case as listed would be a PatchError.
    ({"-": 1}, [OP("remove", "/-")], {}),
    # move
    ({"a": 1, "ab": 2}, [OP("move", "/ab", **{"from": "/a"})], {"ab": 1}),
    ({"a": 1, "a/b": 2}, [OP("move", "/a~1b", **{"from": "/a"})], {"a/b": 1}),
    ({"a": 1}, [OP("move", "/a", **{"from": "/a"})], {"a": 1}),
    ({"a": [1, 2, 3]}, [OP("move", "/a/2", **{"from": "/a/0"})], {"a": [2, 3, 1]}),
    ({"a": [1, 2, 3]}, [OP("move", "/a/0", **{"from": "/a/2"})], {"a": [3, 1, 2]}),
    ({"a": [1, 2, 3]}, [OP("move", "/a/-", **{"from": "/a/0"})], {"a": [2, 3, 1]}),
    ({"a": 1, "b": 2}, [OP("move", "", **{"from": "/a"})], 1),
    # copy
    (
        {"a": {"x": 1}},
        [OP("copy", "/b", **{"from": "/a"}), OP("add", "/b/y", value=2)],
        {"a": {"x": 1}, "b": {"x": 1, "y": 2}},
    ),
    ({"b": 1}, [OP("copy", "/a", **{"from": ""})], {"b": 1, "a": {"b": 1}}),
    (
        {"a": {"x": 1}},
        [OP("copy", "/a/b", **{"from": "/a"})],
        {"a": {"x": 1, "b": {"x": 1}}},
    ),
    ({"b": 1}, [OP("copy", "", **{"from": ""})], {"b": 1}),
    ([1, 2], [OP("copy", "/-", **{"from": "/0"})], [1, 2, 1]),
    # test (JSON equality, type-sensitive)
    ({"a": 1}, [OP("test", "/a", value=1.0)], {"a": 1}),
    ({"a": {"x": 1}}, [OP("test", "/a", value={"x": 1.0})], {"a": {"x": 1}}),
    ({"a": [1]}, [OP("test", "/a", value=[1.0])], {"a": [1]}),
    ({"-": 1}, [OP("test", "/-", value=1)], {"-": 1}),
    # extra members ignored
    ({"a": 1}, [OP("remove", "/a", value=1)], {}),
    ({}, [OP("add", "/a", value=1, x=9)], {"a": 1}),
]

PE_CASES = [
    # Pointer grammar errors
    ({"a": [1]}, [OP("test", "/a/", value=1)]),
    ({"a": 1}, [OP("test", "/a/", value=1)]),
    ({"a": 1}, [OP("replace", "a", value=2)]),
    ({"~2": 1}, [OP("test", "/~2", value=1)]),
    ({"~~1": 1}, [OP("test", "/~~1", value=1)]),
    ({"a": 1}, [OP("test", "/a~", value=1)]),
    # add errors
    ({"a": [1, 2, 3]}, [OP("add", "/a/4", value=3)]),
    ([1, 2], [OP("add", "/3", value=3)]),
    ({"a": 1}, [OP("add", "/b/c", value=1)]),
    ({"a": "xyz"}, [OP("add", "/a/0", value="q")]),
    # remove / replace errors
    ([1, 2, 3], [OP("remove", "/3")]),
    ([1, 2, 3], [OP("replace", "/3", value=9)]),
    ([1, 2, 3], [OP("remove", "/-")]),
    ({"a": 1}, [OP("remove", "")]),
    ({"a": "s"}, [OP("remove", "/a/b")]),
    # move errors
    ({}, [OP("move", "/a", **{"from": "/b"})]),
    ({}, [OP("move", "/a")]),
    ({}, [OP("move", "/a", **{"from": 1})]),
    ([1, 2, 3], [OP("move", "/0", **{"from": "/-"})]),
    ({"a": {"b": 1}}, [OP("move", "/a/b", **{"from": "/a"})]),
    ({"a": 1}, [OP("move", "/a", **{"from": ""})]),
    # copy errors
    ({}, [OP("copy", "/a", **{"from": "/b"})]),
    ({}, [OP("copy", "/a")]),
    # test errors
    ({"a": True}, [OP("test", "/a", value=1)]),
    ({"a": 0}, [OP("test", "/a", value=False)]),
    ({"a": 1}, [OP("test", "/a", value="1")]),
    ({"a": None}, [OP("test", "/a", value=0)]),
    ({"a": [1, 2]}, [OP("test", "/a", value=[2, 1])]),
    ({}, [OP("test", "/b", value=None)]),
    ([1, 2], [OP("test", "/-", value=2)]),
    # structural errors
    ("x", [OP("add", "/a", value=1)]),
    ({}, [{"add": 1}]),
    ({}, [None]),
    ({}, [[]]),
    ({}, [{"path": "/a", "value": 1}]),
    ({}, [{"op": "Add", "path": "/a", "value": 1}]),
    ({}, [{"op": "patch", "path": "/a", "value": 1}]),
    ({}, [{"op": "add", "value": 1}]),
    ({}, [{"op": "add", "path": "/a"}]),
    ({}, [{"op": "replace", "path": "/a"}]),
    ({}, [{"op": "test", "path": "/a"}]),
    ({}, [{"op": "move", "path": "/b"}]),
    ({}, [{"op": "copy", "path": "/b", **{"from": 1}}]),
    ({}, [{"op": "add", "path": 1, "value": 3}]),
    ({}, [{"op": "add", "path": None, "value": 3}]),
    ({}, "notalist"),
    ({}, {"op": "add", "path": "/a", "value": 1}),
    ({}, None),
    # index token grammar on lists
    ([1, 2], [OP("add", "/01", value=3)]),
    ([1, 2], [OP("add", "/00", value=3)]),
    ([1, 2], [OP("add", "/-1", value=3)]),
    ([1, 2], [OP("add", "/+1", value=3)]),
    ([1, 2], [OP("add", "/ 1", value=3)]),
    ([1, 2], [OP("add", "/1.0", value=3)]),
    ([1, 2], [OP("add", "/١", value=3)]),
    ([1, 2], [OP("add", "")]),
    ([1, 2], [OP("add", "/99999999999999999999", value=3)]),
    ([1, 2], [OP("replace", "/01", value=3)]),
    ([1, 2], [OP("remove", "/01")]),
]


class TableTests(unittest.TestCase):
    def test_success_cases(self):
        for i, (doc, patch, expected) in enumerate(OK_CASES):
            with self.subTest(case=i, patch=patch):
                frozen_doc = copy.deepcopy(doc)
                frozen_patch = copy.deepcopy(patch)
                result = apply_patch(doc, patch)
                self.assertEqual(result, expected)
                self.assertEqual(doc, frozen_doc, "doc must not be modified")
                self.assertEqual(patch, frozen_patch, "patch must not be modified")

    def test_error_cases(self):
        for i, (doc, patch) in enumerate(PE_CASES):
            with self.subTest(case=i, patch=patch):
                frozen_doc = copy.deepcopy(doc)
                frozen_patch = copy.deepcopy(patch)
                with self.assertRaises(PatchError):
                    apply_patch(doc, patch)
                self.assertEqual(doc, frozen_doc, "doc must survive the error")
                self.assertEqual(patch, frozen_patch, "patch must not be modified")


class PublicSpecTests(unittest.TestCase):
    def test_public_example(self):
        patch = [
            {"op": "add", "path": "/b", "value": 2},
            {"op": "replace", "path": "/a", "value": 3},
        ]
        self.assertEqual(apply_patch({"a": 1}, patch), {"a": 3, "b": 2})
        self.assertEqual(patch[0], {"op": "add", "path": "/b", "value": 2})

    def test_public_remove(self):
        self.assertEqual(
            apply_patch({"a": [1, 2, 3]}, [{"op": "remove", "path": "/a/1"}]),
            {"a": [1, 3]},
        )

    def test_public_failed_test(self):
        with self.assertRaises(PatchError):
            apply_patch({"a": 1}, [{"op": "test", "path": "/a", "value": 2}])

    def test_patch_error_is_value_error(self):
        self.assertTrue(issubclass(PatchError, ValueError))


class ImmutabilityTests(unittest.TestCase):
    def test_doc_unchanged_when_error_follows_success(self):
        doc = {"a": [1]}
        with self.assertRaises(PatchError):
            apply_patch(
                doc,
                [OP("add", "/a/1", value=2), OP("remove", "/b")],
            )
        self.assertEqual(doc, {"a": [1]})

    def test_empty_patch_returns_deep_copy(self):
        doc = {"a": {"x": 1}}
        result = apply_patch(doc, [])
        self.assertEqual(result, doc)
        self.assertIsNot(result, doc)
        self.assertIsNot(result["a"], doc["a"])
        result["a"]["x"] = 99
        self.assertEqual(doc, {"a": {"x": 1}})

    def test_inserted_value_deep_copied_from_patch(self):
        patch = [{"op": "add", "path": "/a", "value": {"x": [1]}}]
        result = apply_patch({}, patch)
        self.assertEqual(patch[0]["value"], {"x": [1]})
        self.assertIsNot(result["a"], patch[0]["value"])
        result["a"]["x"].append(2)
        self.assertEqual(patch[0]["value"], {"x": [1]})

    def test_no_aliasing_between_two_inserts_of_same_value(self):
        shared = {"x": [1]}
        patch = [
            {"op": "add", "path": "/a", "value": shared},
            {"op": "add", "path": "/b", "value": shared},
        ]
        result = apply_patch({}, patch)
        self.assertIsNot(result["a"], result["b"])
        result["a"]["x"].append(2)
        self.assertEqual(result["b"], {"x": [1]})
        self.assertEqual(shared, {"x": [1]})

    def test_copy_does_not_alias_source(self):
        result = apply_patch({"a": {"x": [1]}}, [OP("copy", "/b", **{"from": "/a"})])
        self.assertIsNot(result["a"], result["b"])
        self.assertIsNot(result["a"]["x"], result["b"]["x"])
        result["b"]["x"].append(2)
        self.assertEqual(result["a"], {"x": [1]})

    def test_result_never_shares_mutable_data_with_doc(self):
        doc = {"a": {"x": 1}, "b": [1, 2]}
        result = apply_patch(doc, [OP("replace", "/b/0", value=10)])
        self.assertEqual(result, {"a": {"x": 1}, "b": [10, 2]})
        self.assertIsNot(result["a"], doc["a"])
        self.assertIsNot(result["b"], doc["b"])
        self.assertEqual(doc, {"a": {"x": 1}, "b": [1, 2]})


class AdditionalSemanticsTests(unittest.TestCase):
    def test_key_with_slash_and_tilde_roundtrip(self):
        doc = {"a/b": 1, "a~b": 2}
        self.assertEqual(
            apply_patch(doc, [OP("test", "/a~1b", value=1), OP("test", "/a~0b", value=2)]),
            {"a/b": 1, "a~b": 2},
        )
        self.assertEqual(
            apply_patch(doc, [OP("add", "/a~1b2", value=3)]),
            {"a/b": 1, "a~b": 2, "a/b2": 3},
        )

    def test_move_evaluates_indices_after_removal(self):
        self.assertEqual(
            apply_patch({"a": [1, 2, 3]}, [OP("move", "/a/0", **{"from": "/a/1"})]),
            {"a": [2, 1, 3]},
        )

    def test_move_from_longer_than_path_is_legal(self):
        self.assertEqual(
            apply_patch({"a": {"b": {"c": 1}}},
                        [OP("move", "/x", **{"from": "/a/b/c"})]),
            {"a": {"b": {}}, "x": 1},
        )

    def test_scalar_document_operations(self):
        self.assertEqual(apply_patch(5, [OP("replace", "", value=None)]), None)
        with self.assertRaises(PatchError):
            apply_patch("s", [OP("remove", "/0")])
        with self.assertRaises(PatchError):
            apply_patch(True, [OP("test", "/x", value=1)])

    def test_root_pointer_on_scalar_doc(self):
        self.assertEqual(apply_patch(5, [OP("test", "", value=5)]), 5)

    def test_add_missing_parent_through_list(self):
        with self.assertRaises(PatchError):
            apply_patch({"a": [1]}, [OP("add", "/a/5/b", value=1)])

    def test_traverse_through_scalar_never_indexes_strings(self):
        for op in (
            OP("add", "/a/0", value="q"),
            OP("remove", "/a/0"),
            OP("replace", "/a/0", value="q"),
            OP("test", "/a/0", value="q"),
            OP("move", "/b", **{"from": "/a/0"}),
            OP("copy", "/b", **{"from": "/a/0"}),
        ):
            with self.subTest(op=op):
                with self.assertRaises(PatchError):
                    apply_patch({"a": "xyz"}, [op])

    def test_no_raw_exceptions_on_hostile_inputs(self):
        hostile = [
            ({}, [OP("remove", "/", value=1)]),  # key "" missing
            ({}, [OP("test", "///", value=1)]),
            ({"a": {"b": 1}}, [OP("move", "/a/b/c", **{"from": "/a/b/c/d"})]),
            ([], [OP("remove", "/0")]),
            ({}, [OP("copy", "", **{"from": "/x"})]),
        ]
        for doc, patch in hostile:
            with self.subTest(doc=doc, patch=patch):
                with self.assertRaises(PatchError):
                    apply_patch(doc, patch)


class RegressionTests(unittest.TestCase):
    """Huge digit tokens must fail as PatchError, not raw ValueError."""

    LONG = "1" * 5000

    def test_huge_index_token_add_is_patch_error(self):
        doc = [1, 2]
        with self.assertRaises(PatchError):
            apply_patch(doc, [{"op": "add", "path": "/" + self.LONG, "value": 3}])
        self.assertEqual(doc, [1, 2])

    def test_huge_index_token_remove_is_patch_error(self):
        doc = [1, 2]
        with self.assertRaises(PatchError):
            apply_patch(doc, [{"op": "remove", "path": "/" + self.LONG}])
        self.assertEqual(doc, [1, 2])

    def test_huge_zero_token_is_patch_error(self):
        with self.assertRaises(PatchError):
            apply_patch([1, 2], [{"op": "add", "path": "/" + "0" * 5000, "value": 3}])

    def test_small_index_still_works(self):
        self.assertEqual(
            apply_patch([1, 2], [{"op": "add", "path": "/2", "value": 3}]),
            [1, 2, 3],
        )


class CoveragePins(unittest.TestCase):
    def test_value_none_matches_none(self):
        self.assertEqual(
            apply_patch({"a": None}, [OP("test", "/a", value=None)]),
            {"a": None},
        )

    def test_decode_tilde_one_then_zero(self):
        # "~1" + "0" decodes to "/" + "0" = "/0"
        self.assertEqual(
            apply_patch({"/0": 1}, [OP("test", "/~10", value=1)]),
            {"/0": 1},
        )

    def test_decode_tilde_zero_then_tilde_one(self):
        # "~0" + "~1" decodes to "~" + "/" = "~/"
        self.assertEqual(
            apply_patch({"~/": 1}, [OP("test", "/~0~1", value=1)]),
            {"~/": 1},
        )

    def test_empty_token_on_list_is_error(self):
        with self.assertRaises(PatchError):
            apply_patch({"a": [1]}, [OP("add", "/a/", value=2)])

    def test_replace_missing_dict_key_is_error(self):
        with self.assertRaises(PatchError):
            apply_patch({"a": 1}, [OP("replace", "/b", value=2)])

    def test_intermediate_dash_traversal_is_error(self):
        with self.assertRaises(PatchError):
            apply_patch({"a": {"-": 1}}, [OP("add", "/a/-/b", value=2)])

    def test_move_prefix_rejection_with_list_parent(self):
        with self.assertRaises(PatchError):
            apply_patch(
                {"a": [1, [2]]},
                [OP("move", "/a/0/x", **{"from": "/a/0"})],
            )

    def test_bool_number_distinction_preserved(self):
        result = apply_patch({"a": True}, [OP("add", "/b", value=1)])
        self.assertIs(result["a"], True)
        self.assertIs(type(result["a"]), bool)
        self.assertIs(type(result["b"]), int)
        self.assertEqual(result["b"], 1)
        self.assertIsNot(result["b"], True)


if __name__ == "__main__":
    unittest.main()
