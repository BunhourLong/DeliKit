import json
import unittest

from notes.store import NoteStore
from notes.search import search
from notes.export import to_json, from_json


class TagNormalizationTests(unittest.TestCase):
    def test_add_normalizes_tags(self):
        store = NoteStore()
        note = store.add("T", tags=("  Work  ", "URGENT", "work", "home"))
        self.assertEqual(note.tags, ("work", "urgent", "home"))

    def test_add_rejects_string_tags(self):
        store = NoteStore()
        with self.assertRaises(ValueError):
            store.add("T", tags="work")

    def test_add_rejects_bad_tags(self):
        store = NoteStore()
        for tags in ((42,), (None,), ("",), ("   ",), ("a b",), ("a\tb",)):
            with self.assertRaises(ValueError):
                store.add("T", tags=tags)

    def test_failed_add_uses_no_id(self):
        store = NoteStore()
        with self.assertRaises(ValueError):
            store.add("T", tags="work")
        with self.assertRaises(ValueError):
            store.add("T", tags=("bad tag",))
        note = store.add("T")
        self.assertEqual(note.id, 1)

    def test_set_tags(self):
        store = NoteStore()
        note = store.add("T", tags=("a",))
        store.set_tags(note.id, ("x", "y"))
        self.assertEqual(store.get(note.id).tags, ("x", "y"))

    def test_set_tags_unknown_id(self):
        store = NoteStore()
        with self.assertRaises(KeyError):
            store.set_tags(9, ("a",))

    def test_failed_set_tags_keeps_old_tags(self):
        store = NoteStore()
        note = store.add("T", tags=("a",))
        with self.assertRaises(ValueError):
            store.set_tags(note.id, ("b c",))
        self.assertEqual(note.tags, ("a",))


class ArchiveTests(unittest.TestCase):
    def setUp(self):
        self.store = NoteStore()
        self.a = self.store.add("A")
        self.b = self.store.add("B")

    def test_new_note_not_archived(self):
        self.assertFalse(self.a.archived)

    def test_archive_and_unarchive(self):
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
            self.store.archive(9)
        with self.assertRaises(KeyError):
            self.store.unarchive(9)

    def test_list_leaves_archived_out(self):
        self.store.archive(self.a.id)
        self.assertEqual([n.id for n in self.store.list()], [self.b.id])
        self.assertEqual([n.id for n in self.store.list(include_archived=True)],
                         [self.a.id, self.b.id])

    def test_get_delete_treat_archived_like_any_other(self):
        self.store.archive(self.a.id)
        self.assertEqual(self.store.get(self.a.id).title, "A")
        self.store.delete(self.a.id)
        with self.assertRaises(KeyError):
            self.store.get(self.a.id)


class SearchTests(unittest.TestCase):
    def setUp(self):
        self.store = NoteStore()
        self.work = self.store.add("standup", "talk to team", tags=("work",))
        self.home = self.store.add("chores", "dishes")
        self.store.add("old", "unused", tags=("work", "done"))

    def test_tag_term_matches_exact_tag(self):
        self.assertEqual([n.id for n in search(self.store, "tag:work")],
                         [self.work.id, self.store.get(3).id])

    def test_tag_term_normalized(self):
        self.assertEqual([n.id for n in search(self.store, "tag:Work")],
                         [self.work.id, self.store.get(3).id])

    def test_bare_tag_term_raises(self):
        with self.assertRaises(ValueError):
            search(self.store, "tag:")

    def test_plain_terms_never_match_tags(self):
        self.assertEqual([n.id for n in search(self.store, "work")], [])

    def test_all_terms_must_match(self):
        self.assertEqual(
            [n.id for n in search(self.store, "tag:work talk")], [self.work.id])
        self.assertEqual(
            [n.id for n in search(self.store, "tag:work talk unused")], [])

    def test_archived_left_out_unless_asked(self):
        self.store.archive(self.work.id)
        self.assertEqual([n.id for n in search(self.store, "tag:work")],
                         [self.store.get(3).id])
        self.assertEqual(
            [n.id for n in search(self.store, "tag:work",
                                  include_archived=True)],
            [self.work.id, self.store.get(3).id])


class ExportTests(unittest.TestCase):
    def test_to_json_version_2(self):
        store = NoteStore()
        store.add("A", "a", tags=("x", "y"))
        note = store.add("B")
        store.archive(note.id)
        doc = json.loads(to_json(store))
        self.assertEqual(doc["version"], 2)
        self.assertEqual(doc["notes"][0],
                         {"id": 1, "title": "A", "body": "a",
                          "tags": ["x", "y"], "archived": False})
        self.assertEqual(doc["notes"][1],
                         {"id": 2, "title": "B", "body": "",
                          "tags": [], "archived": True})

    def test_round_trip(self):
        store = NoteStore()
        store.add("A", "body", tags=("work", "home"))
        note = store.add("B")
        store.archive(note.id)
        text = to_json(store)
        self.assertEqual(to_json(from_json(text)), text)

    def test_from_json_version_1(self):
        text = json.dumps({"version": 1, "notes": [
            {"id": 1, "title": "A", "body": "b"},
            {"id": 2, "title": " B ", "body": ""},
        ]}, sort_keys=True)
        loaded = from_json(text)
        self.assertEqual(loaded.get(1).tags, ())
        self.assertFalse(loaded.get(1).archived)
        self.assertEqual(loaded.get(2).title, "B")
        self.assertEqual(loaded.add("next").id, 3)

    def test_from_json_version_2(self):
        text = json.dumps({"version": 2, "notes": [
            {"id": 4, "title": "A", "body": "", "tags": ["x"],
             "archived": True},
        ]}, sort_keys=True)
        loaded = from_json(text)
        self.assertEqual(loaded.get(4).tags, ("x",))
        self.assertTrue(loaded.get(4).archived)
        self.assertEqual(loaded.add("next").id, 5)

    def test_from_json_rejects_other_versions(self):
        for version in (0, 3, "2", None):
            with self.assertRaises(ValueError):
                from_json(json.dumps({"version": version, "notes": []}))

    def test_from_json_v2_requires_tags_and_archived(self):
        for note in ({"id": 1, "title": "A", "body": ""},
                     {"id": 1, "title": "A", "body": "", "tags": []},
                     {"id": 1, "title": "A", "body": "", "archived": False},
                     {"id": 1, "title": "A", "body": "", "tags": [],
                      "archived": False, "extra": 1}):
            with self.assertRaises(ValueError):
                from_json(json.dumps({"version": 2, "notes": [note]}))

    def test_from_json_dedupes_tags(self):
        loaded = from_json(json.dumps(
            {"version": 2, "notes": [
                {"id": 1, "title": "A", "body": "",
                 "tags": ["ok", "OK", "ok"], "archived": False}]}))
        self.assertEqual(loaded.get(1).tags, ("ok",))

    def test_from_json_rejects_bad_tags(self):
        for tags in ("work", 42, ["ok", 1], [""], ["a b"], [None]):
            with self.assertRaises(ValueError):
                from_json(json.dumps(
                    {"version": 2, "notes": [
                        {"id": 1, "title": "A", "body": "",
                         "tags": tags, "archived": False}]}))

    def test_from_json_rejects_non_bool_archived(self):
        for archived in (1, 0, "false", None):
            with self.assertRaises(ValueError):
                from_json(json.dumps(
                    {"version": 2, "notes": [
                        {"id": 1, "title": "A", "body": "", "tags": [],
                         "archived": archived}]}))

    def test_from_json_rejects_bad_ids(self):
        for id in (0, -1, "1", 1.0, True):
            with self.assertRaises(ValueError):
                from_json(json.dumps(
                    {"version": 1, "notes": [{"id": id, "title": "A",
                                              "body": ""}]}))

    def test_from_json_rejects_duplicate_ids(self):
        note = {"id": 1, "title": "A", "body": ""}
        with self.assertRaises(ValueError):
            from_json(json.dumps({"version": 1, "notes": [note, note]}))

    def test_from_json_keeps_old_error_rules(self):
        with self.assertRaises(ValueError):
            from_json("not json")
        with self.assertRaises(ValueError):
            from_json(json.dumps({"version": 1, "notes": "x"}))
        with self.assertRaises(ValueError):
            from_json(json.dumps(
                {"version": 1, "notes": [{"id": 1, "title": "  ",
                                          "body": ""}]}))
        with self.assertRaises(ValueError):
            from_json(json.dumps(
                {"version": 1, "notes": [{"id": 1, "title": "A",
                                          "body": 3}]}))


if __name__ == "__main__":
    unittest.main()
