import unittest

from jsonpatch import PatchError, apply_patch


class PublicTests(unittest.TestCase):
    def test_add_and_replace(self):
        patch = [{"op": "add", "path": "/b", "value": 2}, {"op": "replace", "path": "/a", "value": 3}]
        self.assertEqual(apply_patch({"a": 1}, patch), {"a": 3, "b": 2})

    def test_remove(self):
        self.assertEqual(apply_patch({"a": [1, 2, 3]}, [{"op": "remove", "path": "/a/1"}]), {"a": [1, 3]})

    def test_failed_test_operation(self):
        with self.assertRaises(PatchError):
            apply_patch({"a": 1}, [{"op": "test", "path": "/a", "value": 2}])


if __name__ == "__main__":
    unittest.main()
