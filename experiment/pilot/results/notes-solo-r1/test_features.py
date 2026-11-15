import json
import unittest

from notes.export import from_json, to_json
from notes.search import search
from notes.store import NoteStore


class TagTests(unittest.TestCase):
    def setUp(self):
        self.store = NoteStore()

    def test_add_normalizes_and_dedupes_tags(self):
        note = self.store.add("t", tags=["  Work ", "LIFE", "work"])
        self.assertIsInstance(note.tags, tuple)
        self.assertEqual(note.tags, ("work", "life"))

    def test_add_rejects_string_tags(self):
        with self.assertRaises(ValueError):
            self.store.add("t", tags="work")

    def test_add_rejects_bad_tags(self):
        for bad in ([42], [None], [""], ["   "], ["a b"], ["w\tb"]):
            with self.assertRaises(ValueError):
                self.store.add("t", tags=bad)

    def test_failed_add_changes_nothing_and_uses_no_id(self):
        with self.assertRaises(ValueError):
            self.store.add("t", tags=["a b"])
        with self.assertRaises(ValueError):
            self.store.add("  ")
        self.assertEqual(self.store.add("ok").id, 1)

    def test_set_tags_replaces(self):
        note = self.store.add("t", tags=["old"])
        self.store.set_tags(note.id, [" new ", "NEW", "fresh"])
        self.assertEqual(self.store.get(note.id).tags, ("new", "fresh"))

    def test_set_tags_unknown_id(self):
        with self.assertRaises(KeyError):
            self.store.set_tags(99, ["a"])

    def test_failed_set_tags_keeps_old(self):
        note = self.store.add("t", tags=["old"])
        with self.assertRaises(ValueError):
            self.store.set_tags(note.id, ["a b"])
        self.assertEqual(self.store.get(note.id).tags, ("old",))


class ArchiveTests(unittest.TestCase):
    def setUp(self):
        self.store = NoteStore()
        self.a = self.store.add("a")
        self.b = self.store.add("b")

    def test_new_note_not_archived(self):
        self.assertFalse(self.a.archived)

    def test_archive_and_unarchive_idempotent(self):
        self.store.archive(self.a.id)
        self.assertTrue(self.store.get(self.a.id).archived)
        self.store.archive(self.a.id)
        self.assertTrue(self.store.get(self.a.id).archived)
        self.store.unarchive(self.a.id)
        self.assertFalse(self.store.get(self.a.id).archived)
        self.store.unarchive(self.a.id)
        self.assertFalse(self.store.get(self.a.id).archived)

    def test_archive_unknown_id(self):
        with self.assertRaises(KeyError):
            self.store.archive(99)
        with self.assertRaises(KeyError):
            self.store.unarchive(99)

    def test_list_hides_archived_unless_asked(self):
        self.store.archive(self.a.id)
        self.assertEqual([n.id for n in self.store.list()], [self.b.id])
        self.assertEqual([n.id for n in self.store.list(include_archived=True)],
                         [self.a.id, self.b.id])

    def test_get_and_delete_treat_archived_normally(self):
        self.store.archive(self.a.id)
        self.assertEqual(self.store.get(self.a.id).title, "a")
        self.store.delete(self.a.id)
        with self.assertRaises(KeyError):
            self.store.get(self.a.id)


class SearchTagTests(unittest.TestCase):
    def setUp(self):
        self.store = NoteStore()
        self.n1 = self.store.add("milk run", "two litres", tags=["errand", "home"])
        self.n2 = self.store.add("report", "send the milk figures", tags=["Work"])

    def test_tag_term_matches_exact_tag(self):
        self.assertEqual([n.id for n in search(self.store, "tag:errand")], [self.n1.id])
        self.assertEqual([n.id for n in search(self.store, "tag:Work")], [self.n2.id])
        self.assertEqual([n.id for n in search(self.store, "tag:nope")], [])

    def test_bare_tag_raises(self):
        with self.assertRaises(ValueError):
            search(self.store, "milk tag:")

    def test_text_terms_never_match_tags(self):
        self.assertEqual([n.id for n in search(self.store, "work")], [])
        self.assertEqual([n.id for n in search(self.store, "errand")], [])
        self.assertEqual([n.id for n in search(self.store, "MILK")], [self.n1.id, self.n2.id])

    def test_every_term_must_match(self):
        self.assertEqual([n.id for n in search(self.store, "milk tag:work")], [self.n2.id])
        self.assertEqual([n.id for n in search(self.store, "milk tag:errand")], [self.n1.id])
        self.assertEqual([n.id for n in search(self.store, "tag:errand tag:home")], [self.n1.id])

    def test_archived_left_out_unless_asked(self):
        self.store.archive(self.n1.id)
        self.assertEqual([n.id for n in search(self.store, "tag:errand")], [])
        self.assertEqual([n.id for n in search(self.store, "tag:errand", include_archived=True)],
                         [self.n1.id])
        self.assertEqual([n.id for n in search(self.store, "", include_archived=True)],
                         [self.n1.id, self.n2.id])


class ExportTests(unittest.TestCase):
    def test_to_json_shape(self):
        store = NoteStore()
        store.add("a", "b", tags=["x"])
        store.archive(1)
        data = json.loads(to_json(store))
        self.assertEqual(data["version"], 2)
        self.assertEqual(data["notes"], [
            {"id": 1, "title": "a", "body": "b", "tags": ["x"], "archived": True}])

    def test_round_trip_identity_and_state(self):
        store = NoteStore()
        store.add("a", "b", tags=["x", "y"])
        store.add("c")
        store.archive(2)
        text = to_json(store)
        self.assertEqual(to_json(from_json(text)), text)
        loaded = from_json(text)
        self.assertEqual(loaded.get(1).tags, ("x", "y"))
        self.assertFalse(loaded.get(1).archived)
        self.assertTrue(loaded.get(2).archived)
        self.assertEqual(loaded.add("next").id, 3)

    def test_v1_loads_without_tags_or_archive(self):
        text = json.dumps({"version": 1, "notes": [
            {"id": 4, "title": "old", "body": "b"}]}, sort_keys=True)
        loaded = from_json(text)
        note = loaded.get(4)
        self.assertEqual((note.title, note.body, note.tags, note.archived),
                         ("old", "b", (), False))
        self.assertEqual(loaded.add("next").id, 5)

    def test_rejects_other_versions(self):
        for version in (3, 0, "1", True, None):
            text = json.dumps({"version": version, "notes": []})
            with self.assertRaises(ValueError):
                from_json(text)

    def test_rejects_bad_documents(self):
        good = {"id": 1, "title": "t", "body": "", "tags": [], "archived": False}
        cases = [
            {"version": 2, "notes": [dict(good, tags="x")]},
            {"version": 2, "notes": [dict(good, tags=["a b"])]},
            {"version": 2, "notes": [dict(good, tags=[3])]},
            {"version": 2, "notes": [dict(good, tags=[" OK "], archived="yes")]},
            {"version": 2, "notes": [dict(good, id=True)]},
            {"version": 2, "notes": [dict(good, id=0)]},
            {"version": 2, "notes": [dict(good, id=-1)]},
            {"version": 2, "notes": [dict(good, id=1.5)]},
            {"version": 2, "notes": [good, dict(good, title="u")]},
            {"version": 2, "notes": [{"id": 1, "title": "t", "body": ""}]},
            {"version": 2, "notes": [dict(good, extra=1)]},
            {"version": 2, "notes": [dict(good, title="  ")]},
            {"version": 1, "notes": [{"id": 1, "title": "t", "body": "", "tags": []}]},
            {"version": 1, "notes": [{"id": 0, "title": "t", "body": ""}]},
            {"version": 1, "notes": [{"id": True, "title": "t", "body": ""}]},
            {"version": 1, "notes": [dict({"id": 1, "title": "t", "body": ""}, extra=1)]},
        ]
        for data in cases:
            with self.assertRaises(ValueError):
                from_json(json.dumps(data))

    def test_loading_keeps_ids_and_continues_after_largest(self):
        text = json.dumps({"version": 2, "notes": [
            {"id": 7, "title": "t", "body": "", "tags": [], "archived": False}]})
        loaded = from_json(text)
        self.assertEqual(loaded.add("next").id, 8)


if __name__ == "__main__":
    unittest.main()
