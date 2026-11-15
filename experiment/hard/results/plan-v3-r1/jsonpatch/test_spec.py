"""Spec tests for RFC 6902 apply_patch. Case numbers refer to TASK.md."""

import unittest

from jsonpatch import PatchError, apply_patch


def add(path, value, **extra):
    return {"op": "add", "path": path, "value": value, **extra}


def replace(path, value, **extra):
    return {"op": "replace", "path": path, "value": value, **extra}


def remove(path, **extra):
    return {"op": "remove", "path": path, **extra}


def moveop(path, frm, **extra):
    return {"op": "move", "path": path, "from": frm, **extra}


def copyop(path, frm, **extra):
    return {"op": "copy", "path": path, "from": frm, **extra}


def testop(path, value, **extra):
    return {"op": "test", "path": path, "value": value, **extra}


class PointerTests(unittest.TestCase):
    # 1. root pointer ""
    def test_1_root_pointer(self):
        self.assertEqual(apply_patch({"a": 1}, [testop("", {"a": 1})]), {"a": 1})
        self.assertEqual(apply_patch({"a": 1}, [replace("", [1])]), [1])
        self.assertEqual(apply_patch({"a": 1}, [add("", {"b": 2})]), {"b": 2})

    # 2. "/" is the empty-string key
    def test_2_empty_key(self):
        self.assertEqual(apply_patch({"": 1}, [testop("/", 1)]), {"": 1})
        self.assertEqual(apply_patch({"": 1}, [add("/", 2)]), {"": 2})
        with self.assertRaises(PatchError):
            apply_patch({"a": 1}, [testop("/", 1)])

    # 3. "//" is two empty tokens
    def test_3_double_empty_tokens(self):
        self.assertEqual(apply_patch({"": {"": 5}}, [testop("//", 5)]), {"": {"": 5}})
        # add may create the final member only (R7): the intermediate ""
        # must exist, so this needs {"": {}} as the document.
        self.assertEqual(apply_patch({"": {}}, [add("//", 1)]), {"": {"": 1}})
        with self.assertRaises(PatchError):
            apply_patch({"": 1}, [testop("//", 1)])
        with self.assertRaises(PatchError):
            apply_patch({}, [add("//", 1)])

    # 4. ~1 unescaping
    def test_4_tilde_one(self):
        self.assertEqual(apply_patch({"a/b": {"c": 2}}, [testop("/a~1b/c", 2)]),
                         {"a/b": {"c": 2}})
        with self.assertRaises(PatchError):
            apply_patch({"a": {"b": 1}}, [testop("/a~1b", 1)])
        self.assertEqual(apply_patch({}, [add("/a~1b", 1)]), {"a/b": 1})

    # 5. unescape order: ~1 first, then ~0
    def test_5_unescape_order(self):
        self.assertEqual(apply_patch({"/": 9, "~1": 10}, [testop("/~01", 10)]),
                         {"/": 9, "~1": 10})

    # 6. invalid escapes
    def test_6_invalid_escape(self):
        with self.assertRaises(PatchError):
            apply_patch({"a~2b": 1}, [testop("/a~2b", 1)])
        with self.assertRaises(PatchError):
            apply_patch({"~": 1}, [testop("/~", 1)])
        with self.assertRaises(PatchError):
            apply_patch({"a": 1}, [add("/a~", 1)])

    # 7. non-empty pointers must start with '/'
    def test_7_missing_leading_slash(self):
        for pointer in ("a", "0", "~0", "a/b"):
            with self.assertRaises(PatchError):
                apply_patch({"a": 1}, [testop(pointer, 1)])

    # 8. leading zeros are not indexes
    def test_8_leading_zeros(self):
        with self.assertRaises(PatchError):
            apply_patch([0, 1, 2], [testop("/01", 1)])
        with self.assertRaises(PatchError):
            apply_patch(["a", "b"], [remove("/01")])
        with self.assertRaises(PatchError):
            apply_patch(["a", "b"], [add("/01", "x")])

    # 9. int()/isdigit() permissiveness traps
    def test_9_index_shape(self):
        with self.assertRaises(PatchError):
            apply_patch(list(range(11)), [testop("/1_0", 10)])
        with self.assertRaises(PatchError):
            apply_patch(["a", "b"], [testop("/ 1 ", "b")])
        with self.assertRaises(PatchError):
            apply_patch(["a", "b"], [testop("/+1", "b")])
        with self.assertRaises(PatchError):
            apply_patch(["a", "b"], [testop("/-1", "b")])
        with self.assertRaises(PatchError):
            apply_patch(list(range(13)), [testop("/١٢", 12)])

    # 10. '-' special only on arrays
    def test_10_dash(self):
        self.assertEqual(apply_patch({"a": [1]}, [add("/a/-", 2)]), {"a": [1, 2]})
        with self.assertRaises(PatchError):
            apply_patch({"a": [1]}, [remove("/a/-")])
        with self.assertRaises(PatchError):
            apply_patch({"a": [1]}, [testop("/a/-", 1)])
        with self.assertRaises(PatchError):
            apply_patch({"a": [1]}, [replace("/a/-", 1)])
        # On objects '-' is an ordinary member name.
        self.assertEqual(apply_patch({"a": {"-": 1}}, [testop("/a/-", 1)]),
                         {"a": {"-": 1}})
        self.assertEqual(apply_patch({"a": {"-": 1}}, [add("/a/-", 2)]),
                         {"a": {"-": 2}})
        self.assertEqual(apply_patch({"a": {"-": 1}}, [remove("/a/-")]), {"a": {}})
        self.assertEqual(apply_patch({"a": {}}, [add("/a/-", 1)]), {"a": {"-": 1}})

    # 11. numeric tokens are ordinary names on objects
    def test_11_numeric_tokens_on_objects(self):
        self.assertEqual(apply_patch({"0": "x"}, [testop("/0", "x")]), {"0": "x"})
        self.assertEqual(apply_patch({"01": "x"}, [testop("/01", "x")]), {"01": "x"})
        self.assertEqual(apply_patch({"a": {}}, [add("/a/5", 1)]), {"a": {"5": 1}})
        with self.assertRaises(PatchError):
            apply_patch({"a": [0]}, [add("/a/5", 1)])

    # 12. navigating through scalars / into array elements
    def test_12_navigation(self):
        with self.assertRaises(PatchError):
            apply_patch({"a": 1}, [add("/a/b", 1)])
        with self.assertRaises(PatchError):
            apply_patch({"a": None}, [add("/a/b", 1)])
        self.assertEqual(apply_patch({"a": [{}]}, [add("/a/0/b", 2)]),
                         {"a": [{"b": 2}]})


class AddRemoveReplaceTests(unittest.TestCase):
    # 13. add on an object replaces the member, no merge
    def test_13_add_replaces(self):
        self.assertEqual(apply_patch({"a": 1}, [add("/a", 2)]), {"a": 2})
        self.assertEqual(apply_patch({"a": {"x": 1}}, [add("/a", {"y": 2})]),
                         {"a": {"y": 2}})

    # 14. add creates the final member only
    def test_14_add_no_intermediate(self):
        with self.assertRaises(PatchError):
            apply_patch({}, [add("/a/b", 1)])
        self.assertEqual(apply_patch({"a": {}}, [add("/a/b", 1)]), {"a": {"b": 1}})

    # 15. array add semantics
    def test_15_array_add(self):
        self.assertEqual(apply_patch(["a", "b"], [add("/1", "x")]), ["a", "x", "b"])
        self.assertEqual(apply_patch(["a", "b"], [add("/2", "c")]), ["a", "b", "c"])
        with self.assertRaises(PatchError):
            apply_patch(["a", "b"], [add("/3", "c")])
        self.assertEqual(apply_patch([], [add("/0", 1)]), [1])

    # 16. remove/replace/test require existence; add may append
    def test_16_existence_required(self):
        for make in (lambda p: replace(p, 1), remove, lambda p: testop(p, 1)):
            with self.assertRaises(PatchError):
                apply_patch({"a": 1}, [make("/b")])
            with self.assertRaises(PatchError):
                apply_patch(["a"], [make("/1")])
        self.assertEqual(apply_patch(["a"], [add("/1", 2)]), ["a", 2])

    # 17. existing falsy/null values count as existing
    def test_17_falsy_values(self):
        self.assertEqual(apply_patch({"a": None}, [testop("/a", None)]), {"a": None})
        self.assertEqual(apply_patch({"a": None}, [remove("/a")]), {})
        self.assertEqual(apply_patch({"a": None}, [replace("/a", 1)]), {"a": 1})
        self.assertEqual(apply_patch({"a": None}, [add("/a", 2)]), {"a": 2})
        self.assertEqual(apply_patch({"a": 1}, [replace("/a", None)]), {"a": None})
        self.assertEqual(apply_patch({"a": 1}, [add("/b", None)]), {"a": 1, "b": None})
        for value in (0, False, "", [], {}):
            self.assertEqual(apply_patch({}, [add("/a", value)]), {"a": value})

    # 18. root as move/copy destination
    def test_18_root_destination(self):
        self.assertEqual(apply_patch({"a": 1}, [copyop("", "/a")]), 1)
        self.assertEqual(apply_patch({"a": 1, "b": 2}, [moveop("", "/a")]), 1)


class MoveCopyTests(unittest.TestCase):
    # 19. copy from the root
    def test_19_copy_from_root(self):
        result = apply_patch({"a": 1}, [copyop("/b", "")])
        self.assertEqual(result, {"a": 1, "b": {"a": 1}})
        self.assertIsNot(result["b"], result)

    # 20. 'from' required and must exist
    def test_20_from_required(self):
        with self.assertRaises(PatchError):
            apply_patch({"a": 1}, [{"op": "move", "path": "/b"}])
        with self.assertRaises(PatchError):
            apply_patch({"a": 1}, [{"op": "copy", "path": "/b"}])
        with self.assertRaises(PatchError):
            apply_patch({}, [moveop("/b", "/a")])
        with self.assertRaises(PatchError):
            apply_patch({}, [copyop("/b", "/a")])
        with self.assertRaises(PatchError):
            apply_patch({"a": 1}, [{"op": "move", "path": "/b", "from": None}])

    # 21. proper token-prefix rule for move
    def test_21_prefix_rule(self):
        with self.assertRaises(PatchError):
            apply_patch({"a": {"b": 1}}, [moveop("/a/b", "/a")])
        with self.assertRaises(PatchError):
            apply_patch({"b": 1}, [moveop("/b", "")])
        self.assertEqual(apply_patch({"a": 1, "ab": 2}, [moveop("/ab", "/a")]),
                         {"ab": 1})
        self.assertEqual(apply_patch({"a": 1, "a/b": 2}, [moveop("/a~1b", "/a")]),
                         {"a/b": 1})
        # Moving to an ancestor is fine.
        self.assertEqual(apply_patch({"a": {"b": 1}}, [moveop("/a", "/a/b")]),
                         {"a": 1})

    # 22. move to the same location is a no-op
    def test_22_move_same_location(self):
        self.assertEqual(apply_patch({"a": 1}, [moveop("/a", "/a")]), {"a": 1})
        self.assertEqual(apply_patch([1, 2], [moveop("/0", "/0")]), [1, 2])
        self.assertEqual(apply_patch({"a": 1}, [moveop("", "")]), {"a": 1})

    # 23. move destination evaluated after removal
    def test_23_move_after_removal(self):
        doc = {"foo": ["all", "grass", "cows", "eat"]}
        self.assertEqual(
            apply_patch(doc, [moveop("/foo/3", "/foo/1")]),
            {"foo": ["all", "cows", "eat", "grass"]},
        )
        self.assertEqual(apply_patch([1, 2], [moveop("/1", "/0")]), [2, 1])
        with self.assertRaises(PatchError):
            apply_patch([1, 2], [moveop("/2", "/0")])
        self.assertEqual(apply_patch([1, 2, 3], [moveop("/2", "/0")]), [2, 3, 1])

    # 24. move destination uses add semantics
    def test_24_move_add_semantics(self):
        self.assertEqual(apply_patch({"a": 1, "b": 2}, [moveop("/b", "/a")]),
                         {"b": 1})
        self.assertEqual(
            apply_patch({"a": [1, 2], "b": 9}, [moveop("/a/1", "/b")]),
            {"a": [1, 9, 2]},
        )
        with self.assertRaises(PatchError):
            apply_patch({"a": [0], "b": 1}, [moveop("/a/5", "/b")])
        with self.assertRaises(PatchError):
            apply_patch({"a": 1}, [moveop("/b/c", "/a")])

    # 25. copy uses add semantics
    def test_25_copy_add_semantics(self):
        self.assertEqual(apply_patch({"a": 1}, [copyop("/b", "/a")]),
                         {"a": 1, "b": 1})
        self.assertEqual(apply_patch({"a": 1, "b": 2}, [copyop("/b", "/a")]),
                         {"a": 1, "b": 1})
        self.assertEqual(apply_patch({"a": [1, 2]}, [copyop("/a/0", "/a/0")]),
                         {"a": [1, 1, 2]})
        self.assertEqual(apply_patch({"a": 1}, [copyop("/a", "/a")]), {"a": 1})
        self.assertEqual(apply_patch([1, 2], [copyop("/2", "/0")]), [1, 2, 1])

    # 26. copy deep-copies; no aliasing or cycles
    def test_26_copy_deep(self):
        result = apply_patch({"a": {"x": 1}}, [copyop("/b", "/a")])
        self.assertEqual(result, {"a": {"x": 1}, "b": {"x": 1}})
        self.assertIsNot(result["a"], result["b"])
        # Nested immutable scalars (int 1) are always identical in CPython
        # (interning), so non-aliasing is proven with mutable nested values.
        result = apply_patch({"a": {"x": [1]}}, [copyop("/b", "/a")])
        self.assertEqual(result, {"a": {"x": [1]}, "b": {"x": [1]}})
        self.assertIsNot(result["a"], result["b"])
        self.assertIsNot(result["a"]["x"], result["b"]["x"])

        result = apply_patch(
            {"a": {"x": 1}}, [copyop("/b", "/a"), replace("/a/x", 2)]
        )
        self.assertEqual(result, {"a": {"x": 2}, "b": {"x": 1}})

        result = apply_patch({"a": {}}, [copyop("/a/b", "/a")])
        self.assertEqual(result, {"a": {"b": {}}})
        self.assertIsNot(result["a"]["b"], result["a"])

        result = apply_patch({"a": [1]}, [copyop("/a/-", "/a")])
        self.assertEqual(result, {"a": [1, [1]]})
        self.assertIsNot(result["a"][1], result["a"])

        result = apply_patch({"a": {}}, [copyop("/a/b", "")])
        self.assertEqual(result, {"a": {"b": {"a": {}}}})


class TestOperationTests(unittest.TestCase):
    # 27. bools/literals equal only themselves
    def test_27_literals(self):
        for doc, value in (
            ({"a": True}, 1),
            ({"a": 1}, True),
            ({"a": False}, 0),
            ({"a": [True]}, [1]),
            ({"a": {"x": True}}, {"x": 1}),
        ):
            with self.assertRaises(PatchError):
                apply_patch(doc, [testop("/a", value)])

    # 28. int/float compare numerically, nested
    def test_28_numeric(self):
        for doc, value in (
            ({"a": 1}, 1.0),
            ({"a": 1.0}, 1),
            ({"a": [1]}, [1.0]),
            ({"a": {"x": 1}}, {"x": 1.0}),
        ):
            self.assertEqual(apply_patch(doc, [testop("/a", value)]), doc)

    # 29. strings exact
    def test_29_strings(self):
        with self.assertRaises(PatchError):
            apply_patch({"a": "1"}, [testop("/a", 1)])
        with self.assertRaises(PatchError):
            apply_patch({"/": 9, "~1": 10}, [testop("/~01", "10")])

    # 30. arrays positional, objects unordered
    def test_30_containers(self):
        with self.assertRaises(PatchError):
            apply_patch({"a": [1, 2]}, [testop("/a", [2, 1])])
        with self.assertRaises(PatchError):
            apply_patch({"a": [1]}, [testop("/a", [1, 1])])
        with self.assertRaises(PatchError):
            apply_patch({"a": [1, 1]}, [testop("/a", [1])])
        self.assertEqual(apply_patch({"a": {"x": 1, "y": 2}},
                                     [testop("/a", {"y": 2, "x": 1})]),
                         {"a": {"x": 1, "y": 2}})
        with self.assertRaises(PatchError):
            apply_patch({"a": {"x": 1}}, [testop("/a", {"x": 1, "y": 2})])

    # 31. test requires existence
    def test_31_test_existence(self):
        with self.assertRaises(PatchError):
            apply_patch({}, [testop("/a", None)])
        with self.assertRaises(PatchError):
            apply_patch([1], [testop("/1", 1)])
        with self.assertRaises(PatchError):
            apply_patch([1], [testop("/-", 1)])
        self.assertEqual(apply_patch({"-": 1}, [testop("/-", 1)]), {"-": 1})


class ErrorTests(unittest.TestCase):
    # 32. RFC errors raise PatchError specifically
    def test_32_patch_error_type(self):
        cases = (
            ({"a": 1}, [add("/a/b", 1)]),
            ([1, 2], [testop("/x", 1)]),
            ({"a": 1}, [remove("/x")]),
            ([1], [replace("/5", 1)]),
            ({"a": 1}, [{"op": "frobnicate", "path": "/a"}]),
            ({"a": 1}, [{"op": "Add", "path": "/a", "value": 1}]),
            ({"a": 1}, [{"op": "add", "path": 5, "value": 1}]),
            ({"a": 1}, [{"op": "add", "value": 1}]),
            ({"a": 1}, [{"path": "/a", "value": 1}]),
        )
        for doc, patch in cases:
            with self.assertRaises(PatchError):
                apply_patch(doc, patch)

    # 33. required 'value' means presence, not truthiness
    def test_33_value_presence(self):
        with self.assertRaises(PatchError):
            apply_patch({"a": None}, [{"op": "test", "path": "/a"}])
        with self.assertRaises(PatchError):
            apply_patch({}, [{"op": "add", "path": "/b"}])
        with self.assertRaises(PatchError):
            apply_patch({"a": 1}, [{"op": "replace", "path": "/a"}])

    # 34. extra members ignored
    def test_34_extra_members(self):
        self.assertEqual(apply_patch({}, [add("/baz", "qux", xyz=123)]),
                         {"baz": "qux"})
        self.assertEqual(apply_patch({"a": 1}, [remove("/a", value=99)]), {})
        self.assertEqual(
            apply_patch({"a": 1}, [replace("/a", 2, **{"from": "/missing"})]),
            {"a": 2},
        )
        self.assertEqual(apply_patch({"a": 1}, [moveop("/b", "/a", value=9)]),
                         {"b": 1})


class SequenceAtomicityTests(unittest.TestCase):
    # 35. ops apply sequentially
    def test_35_sequential(self):
        self.assertEqual(apply_patch({}, [add("/a", {}), add("/a/b", 1)]),
                         {"a": {"b": 1}})
        # remove /a/0 leaves [2]; replace at index 0 of [2] can only give [9].
        # (The case list's stated {"a":[9,2]} matches add, not replace.)
        self.assertEqual(
            apply_patch({"a": [1, 2]}, [remove("/a/0"), replace("/a/0", 9)]),
            {"a": [9]},
        )
        self.assertEqual(
            apply_patch({"a": [1, 2]}, [remove("/a/0"), add("/a/0", 9)]),
            {"a": [9, 2]},
        )
        self.assertEqual(
            apply_patch({"a": 1}, [replace("/a", 2), testop("/a", 2)]), {"a": 2}
        )

    # 36. atomicity: doc (and patch) unchanged after mid-patch error
    def test_36_atomicity(self):
        doc = {"a": 1}
        with self.assertRaises(PatchError):
            apply_patch(doc, [replace("/a", 2), testop("/a", 3)])
        self.assertEqual(doc, {"a": 1})

        doc = {"a": {"b": [1]}}
        with self.assertRaises(PatchError):
            apply_patch(doc, [add("/a/b/-", 2), remove("/missing")])
        self.assertEqual(doc, {"a": {"b": [1]}})

        doc = {"a": 1}
        patch = [add("/a", 2), {"op": "frobnicate", "path": "/a"}]
        with self.assertRaises(PatchError):
            apply_patch(doc, patch)
        self.assertEqual(doc, {"a": 1})
        self.assertEqual(patch, [add("/a", 2), {"op": "frobnicate", "path": "/a"}])


class ImmutabilityTests(unittest.TestCase):
    # 37. doc/patch never modified on success; no shared mutable data
    def test_37_no_mutation_success(self):
        doc = {"a": {"b": [1]}}
        result = apply_patch(doc, [add("/a/b/-", 2)])
        self.assertEqual(result, {"a": {"b": [1, 2]}})
        self.assertEqual(doc, {"a": {"b": [1]}})
        self.assertIsNot(result, doc)
        self.assertIsNot(result["a"], doc["a"])
        self.assertIsNot(result["a"]["b"], doc["a"]["b"])

        patch = [add("/a", []), add("/a/-", 1)]
        result = apply_patch({}, patch)
        self.assertEqual(result, {"a": [1]})
        self.assertEqual(patch[0]["value"], [])
        self.assertIsNot(result["a"], patch[0]["value"])
        # Nested mutable data inserted from the patch is copied too
        # (immutable ints like the 1 above are always identical in CPython).
        value = {"k": [1, 2]}
        result = apply_patch({}, [add("/a", value)])
        self.assertEqual(result, {"a": {"k": [1, 2]}})
        self.assertIsNot(result["a"], value)
        self.assertIsNot(result["a"]["k"], value["k"])

        doc = {"a": {"x": [1]}, "b": 2}
        result = apply_patch(doc, [replace("/b", {"y": doc["a"]})])
        self.assertIsNot(result["b"]["y"], doc["a"])
        self.assertIsNot(result["b"]["y"]["x"], doc["a"]["x"])

    # 38. empty patch
    def test_38_empty_patch(self):
        doc = {"a": [1]}
        result = apply_patch(doc, [])
        self.assertEqual(result, {"a": [1]})
        self.assertIsNot(result, doc)
        self.assertIsNot(result["a"], doc["a"])
        self.assertIsNone(apply_patch(None, []))

    # 39. malformed patch (defensive)
    def test_39_malformed_patch(self):
        with self.assertRaises(PatchError):
            apply_patch({}, "x")
        with self.assertRaises(PatchError):
            apply_patch({}, [1])


class DepthRobustnessTests(unittest.TestCase):
    """Fixes A/B/C: no recursion in deep-copy/equality; int() cap is guarded."""

    @staticmethod
    def _deep_list(depth):
        doc = []
        for _ in range(depth):
            doc = [doc]
        return doc

    @staticmethod
    def _deep_dict(depth):
        doc = {}
        for _ in range(depth):
            doc = {"child": doc}
        return doc

    # Fix A: ~600-deep nested list, empty patch (entry deepcopy was the limiter)
    def test_40_deep_list_empty_patch(self):
        doc = self._deep_list(600)
        result = apply_patch(doc, [])
        self.assertEqual(result, doc)
        self.assertIsNot(result, doc)
        # No shared mutable data at any level.
        cur_r, cur_d = result, doc
        for _ in range(600):
            self.assertIsNot(cur_r, cur_d)
            cur_r, cur_d = cur_r[0], cur_d[0]

    # Fix A: ~600-deep nested list, a real op at the deepest point
    def test_41_deep_list_real_op(self):
        doc = self._deep_list(600)
        tokens = "/0" * 600  # 600 hops down to the innermost (empty) list
        result = apply_patch(doc, [add(tokens + "/-", "x")])
        expected = self._deep_list(600)
        cur_e = expected
        for _ in range(600):
            cur_e = cur_e[0]
        cur_e.append("x")
        self.assertEqual(result, expected)
        self.assertEqual(doc, self._deep_list(600))  # doc unchanged

    # Fix B: ~600-deep dict with a test at the root
    def test_42_deep_dict_test_at_root(self):
        doc = self._deep_dict(600)
        self.assertEqual(apply_patch(doc, [testop("", doc)]), doc)

    # Fix C: 5000-digit index token must be PatchError, not a bare ValueError
    def test_43_huge_digit_index(self):
        token = "/" + "9" * 5000
        with self.assertRaises(PatchError):
            apply_patch([1], [add(token, 1)])
        with self.assertRaises(PatchError):
            apply_patch([1], [testop(token, 1)])
        with self.assertRaises(PatchError):
            apply_patch([1], [remove(token)])

    def test_44_patch_error_is_value_error(self):
        self.assertTrue(issubclass(PatchError, ValueError))

    # '-' at a root array: add appends; other ops reject it (RFC 6902 §4.1)
    def test_45_root_array_dash(self):
        self.assertEqual(apply_patch([1, 2], [add("/-", 3)]), [1, 2, 3])
        with self.assertRaises(PatchError):
            apply_patch([1, 2], [remove("/-")])
        with self.assertRaises(PatchError):
            apply_patch([1, 2], [testop("/-", 1)])
        with self.assertRaises(PatchError):
            apply_patch([1, 2], [replace("/-", 1)])

    # move to '-' appends after removal
    def test_46_move_to_dash(self):
        self.assertEqual(apply_patch([1, 2], [moveop("/-", "/0")]), [2, 1])


if __name__ == "__main__":
    unittest.main()
