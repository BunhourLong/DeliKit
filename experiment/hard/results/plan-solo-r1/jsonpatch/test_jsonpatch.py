import unittest

from jsonpatch import PatchError, apply_patch


class PublicTests(unittest.TestCase):
    def test_add_and_replace(self):
        patch = [
            {"op": "add", "path": "/b", "value": 2},
            {"op": "replace", "path": "/a", "value": 3},
        ]
        self.assertEqual(apply_patch({"a": 1}, patch), {"a": 3, "b": 2})

    def test_remove(self):
        self.assertEqual(
            apply_patch({"a": [1, 2, 3]}, [{"op": "remove", "path": "/a/1"}]),
            {"a": [1, 3]},
        )

    def test_failed_test_operation(self):
        with self.assertRaises(PatchError):
            apply_patch({"a": 1}, [{"op": "test", "path": "/a", "value": 2}])


class AddTests(unittest.TestCase):
    def test_add_to_object(self):
        self.assertEqual(
            apply_patch({"a": 1}, [{"op": "add", "path": "/b", "value": [1, 2]}]),
            {"a": 1, "b": [1, 2]},
        )

    def test_add_replaces_existing_object_member(self):
        self.assertEqual(
            apply_patch({"a": 1}, [{"op": "add", "path": "/a", "value": 2}]),
            {"a": 2},
        )

    def test_add_creates_nested(self):
        patch = [{"op": "add", "path": "/a/b", "value": 1}]
        self.assertEqual(apply_patch({"a": {}}, patch), {"a": {"b": 1}})

    def test_add_to_root(self):
        self.assertEqual(
            apply_patch({"a": 1}, [{"op": "add", "path": "", "value": [9]}]), [9]
        )

    def test_array_insert_and_append(self):
        patch = [
            {"op": "add", "path": "/arr/1", "value": "x"},
            {"op": "add", "path": "/arr/3", "value": "y"},
            {"op": "add", "path": "/arr/-", "value": "z"},
        ]
        result = apply_patch({"arr": [1, 2, 3]}, patch)
        self.assertEqual(result, {"arr": [1, "x", 2, "y", 3, "z"]})

    def test_empty_member_name(self):
        self.assertEqual(
            apply_patch({}, [{"op": "add", "path": "/", "value": 1}]), {"": 1}
        )

    def test_add_errors(self):
        cases = [
            ({"arr": [1]}, [{"op": "add", "path": "/arr/2", "value": 9}]),
            ({"arr": [1]}, [{"op": "add", "path": "/arr/-/x", "value": 9}]),
            ({"a": 1}, [{"op": "add", "path": "/a/b", "value": 9}]),
            ({"a": 1}, [{"op": "add", "path": "/missing/b", "value": 9}]),
            ([1], [{"op": "add", "path": "/01", "value": 9}]),
            ([1], [{"op": "add", "path": "/x", "value": 9}]),
            ({"a": 1}, [{"op": "add", "path": "/b"}]),
        ]
        for doc, patch in cases:
            with self.assertRaises(PatchError, msg=str((doc, patch))):
                apply_patch(doc, patch)


class RemoveTests(unittest.TestCase):
    def test_remove_object_member(self):
        self.assertEqual(
            apply_patch({"a": 1, "b": 2}, [{"op": "remove", "path": "/a"}]), {"b": 2}
        )

    def test_remove_array_element(self):
        self.assertEqual(
            apply_patch([1, 2, 3], [{"op": "remove", "path": "/0"}]), [2, 3]
        )

    def test_remove_nested(self):
        self.assertEqual(
            apply_patch({"a": {"b": 2}}, [{"op": "remove", "path": "/a/b"}]), {"a": {}}
        )

    def test_remove_errors(self):
        cases = [
            ({"a": 1}, [{"op": "remove", "path": "/b"}]),
            ([1], [{"op": "remove", "path": "/1"}]),
            ([1], [{"op": "remove", "path": "/-"}]),
            ([1], [{"op": "remove", "path": ""}]),
            ({"a": {"b": 1}}, [{"op": "remove", "path": "/a/b/c"}]),
        ]
        for doc, patch in cases:
            with self.assertRaises(PatchError, msg=str((doc, patch))):
                apply_patch(doc, patch)


class ReplaceTests(unittest.TestCase):
    def test_replace(self):
        self.assertEqual(
            apply_patch({"a": {"b": 1}}, [{"op": "replace", "path": "/a/b", "value": 2}]),
            {"a": {"b": 2}},
        )

    def test_replace_array_element(self):
        self.assertEqual(
            apply_patch({"a": [1]}, [{"op": "replace", "path": "/a/0", "value": 9}]),
            {"a": [9]},
        )

    def test_replace_requires_existing_target(self):
        cases = [
            ({"a": 1}, [{"op": "replace", "path": "/b", "value": 2}]),
            ([1], [{"op": "replace", "path": "/1", "value": 2}]),
            ([1], [{"op": "replace", "path": "/-", "value": 2}]),
        ]
        for doc, patch in cases:
            with self.assertRaises(PatchError, msg=str((doc, patch))):
                apply_patch(doc, patch)

    def test_replace_root(self):
        self.assertEqual(
            apply_patch([1], [{"op": "replace", "path": "", "value": {"x": 1}}]),
            {"x": 1},
        )


class MoveCopyTests(unittest.TestCase):
    def test_move_object_member(self):
        patch = [{"op": "move", "from": "/a", "path": "/b"}]
        self.assertEqual(apply_patch({"a": 1, "c": 3}, patch), {"b": 1, "c": 3})

    def test_move_array_element(self):
        patch = [{"op": "move", "from": "/0", "path": "/1"}]
        self.assertEqual(apply_patch(["a", "b", "c"], patch), ["b", "a", "c"])

    def test_move_to_self_is_noop(self):
        self.assertEqual(
            apply_patch({"a": [1]}, [{"op": "move", "from": "/a", "path": "/a"}]),
            {"a": [1]},
        )

    def test_move_upward_is_allowed(self):
        patch = [{"op": "move", "from": "/a/b", "path": "/b"}]
        self.assertEqual(apply_patch({"a": {"b": [1, 2]}}, patch), {"a": {}, "b": [1, 2]})

    def test_copy(self):
        patch = [{"op": "copy", "from": "/a", "path": "/b"}]
        self.assertEqual(apply_patch({"a": 1}, patch), {"a": 1, "b": 1})

    def test_move_copy_errors(self):
        cases = [
            ({"a": 1}, [{"op": "move", "from": "/x", "path": "/y"}]),
            ({"a": 1}, [{"op": "copy", "from": "/x", "path": "/y"}]),
            ({"a": {"b": 1}}, [{"op": "move", "from": "/a", "path": "/a/b"}]),
            ({"a": 1}, [{"op": "copy", "from": "", "path": "/a"}]),
            ({"a": 1}, [{"op": "move", "from": "", "path": "/a"}]),
            ({"a": 1}, [{"op": "move", "from": "/a", "path": "/a/b/c"}]),
        ]
        for doc, patch in cases:
            with self.assertRaises(PatchError, msg=str((doc, patch))):
                apply_patch(doc, patch)


class TestOpTests(unittest.TestCase):
    def test_passing_test(self):
        self.assertEqual(
            apply_patch({"a": [1, 2]}, [{"op": "test", "path": "/a/1", "value": 2}]),
            {"a": [1, 2]},
        )

    def test_types_must_match(self):
        with self.assertRaises(PatchError):
            apply_patch({"a": 1}, [{"op": "test", "path": "/a", "value": True}])
        with self.assertRaises(PatchError):
            apply_patch({"a": True}, [{"op": "test", "path": "/a", "value": 1}])
        self.assertTrue(
            apply_patch({"a": 1.0}, [{"op": "test", "path": "/a", "value": 1}])
        )

    def test_test_missing_member(self):
        with self.assertRaises(PatchError):
            apply_patch({}, [{"op": "test", "path": "/a", "value": None}])


class PointerTests(unittest.TestCase):
    def test_escapes(self):
        doc = {"a/b": 1, "m~n": 2}
        self.assertEqual(
            apply_patch(doc, [{"op": "remove", "path": "/a~1b"}]), {"m~n": 2}
        )
        self.assertEqual(
            apply_patch(doc, [{"op": "remove", "path": "/m~0n"}]), {"a/b": 1}
        )

    def test_invalid_escape(self):
        with self.assertRaises(PatchError):
            apply_patch({"~x": 1}, [{"op": "remove", "path": "/~2x"}])
        with self.assertRaises(PatchError):
            apply_patch({"a": 1}, [{"op": "remove", "path": "/a~"}])

    def test_invalid_pointer(self):
        with self.assertRaises(PatchError):
            apply_patch({"a": 1}, [{"op": "remove", "path": "a"}])


class MalformedPatchTests(unittest.TestCase):
    def test_bad_operations(self):
        cases = [
            [{"op": "rename", "path": "/a", "value": 1}],
            [{"path": "/a", "value": 1}],
            [{"op": 1, "path": "/a", "value": 1}],
            [{"op": "add", "value": 1}],
            [{"op": "add", "path": 5, "value": 1}],
            [{"op": "move", "path": "/a"}],
            ["not an object"],
            "not a list",
        ]
        for patch in cases:
            with self.assertRaises(PatchError, msg=str(patch)):
                apply_patch({"a": 1}, patch)

    def test_patch_is_not_an_error_for_extra_members(self):
        patch = [{"op": "remove", "path": "/a", "extra": "ignored"}]
        self.assertEqual(apply_patch({"a": 1}, patch), {})


class ImmutabilityTests(unittest.TestCase):
    def test_doc_and_patch_unchanged(self):
        doc = {"a": [1, 2], "b": {"c": 3}}
        patch = [
            {"op": "add", "path": "/b/c", "value": {"x": [9]}},
            {"op": "move", "from": "/a/0", "path": "/a/-"},
        ]
        doc_before = repr(doc)
        patch_before = repr(patch)
        result = apply_patch(doc, patch)
        self.assertEqual(repr(doc), doc_before)
        self.assertEqual(repr(patch), patch_before)
        self.assertEqual(result, {"a": [2, 1], "b": {"c": {"x": [9]}}})

    def test_result_independent_of_patch(self):
        shared = {"n": [1]}
        patch = [{"op": "add", "path": "/a", "value": shared}]
        result = apply_patch({}, patch)
        result["a"]["n"].append(2)
        self.assertEqual(shared, {"n": [1]})
        self.assertEqual(patch[0]["value"], {"n": [1]})

    def test_doc_unchanged_after_error(self):
        doc = {"a": 1}
        with self.assertRaises(PatchError):
            apply_patch(doc, [{"op": "add", "path": "/b", "value": 2},
                              {"op": "remove", "path": "/missing"}])
        self.assertEqual(doc, {"a": 1})


class SequenceTests(unittest.TestCase):
    def test_operations_see_earlier_changes(self):
        patch = [
            {"op": "add", "path": "/a", "value": {}},
            {"op": "add", "path": "/a/b", "value": 1},
            {"op": "test", "path": "/a/b", "value": 1},
        ]
        self.assertEqual(apply_patch({}, patch), {"a": {"b": 1}})

    def test_move_after_add(self):
        patch = [
            {"op": "add", "path": "/a", "value": 1},
            {"op": "move", "from": "/a", "path": "/b"},
        ]
        self.assertEqual(apply_patch({}, patch), {"b": 1})


class PatchErrorTypeTests(unittest.TestCase):
    def test_patch_error_is_value_error(self):
        self.assertTrue(issubclass(PatchError, ValueError))


if __name__ == "__main__":
    unittest.main()
