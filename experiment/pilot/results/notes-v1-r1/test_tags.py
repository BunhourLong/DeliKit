import json
import unittest

from notes.store import NoteStore
from notes.search import search
from notes.export import to_json, from_json


def v1_doc(notes):
    return json.dumps({"version": 1, "notes": notes}, sort_keys=True)


class TagRulesTests(unittest.TestCase):
    def setUp(self):
        self.store = NoteStore()

    def test_tags_normalized_and_deduped(self):
        note = self.store.add("T", tags=["  Work ", "HOME", "work"])
        self.assertEqual(note.tags, ("work", "home"))
        self.assertIsInstance(note.tags, tuple)

    def test_tags_string_raises(self):
        with self.assertRaises(ValueError):
            self.store.add("T", tags="work")

    def test_bad_tags_raise(self):
        for bad in ([42], [""], ["  "], ["a b"], ["a\tb"]):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    self.store.add("T", tags=bad)

    def test_failed_add_uses_no_id(self):
        with self.assertRaises(ValueError):
            self.store.add("T", tags=["a b"])
        self.assertEqual(self.store.add("ok").id, 1)

    def test_set_tags(self):
        note = self.store.add("T", tags=["old"])
        self.store.set_tags(note.id, ["new", "New"])
        self.assertEqual(note.tags, ("new",))
        with self.assertRaises(KeyError):
            self.store.set_tags(99, ["x"])
        with self.assertRaises(ValueError):
            self.store.set_tags(note.id, ["a b"])
        self.assertEqual(note.tags, ("new",))


class ArchiveTests(unittest.TestCase):
    def setUp(self):
        self.store = NoteStore()

    def test_new_note_not_archived(self):
        self.assertFalse(self.store.add("T").archived)

    def test_archive_idempotent(self):
        note = self.store.add("T")
        self.store.archive(note.id)
        self.store.archive(note.id)
        self.assertTrue(note.archived)
        self.store.unarchive(note.id)
        self.store.unarchive(note.id)
        self.assertFalse(note.archived)

    def test_archive_unknown_id(self):
        with self.assertRaises(KeyError):
            self.store.archive(7)
        with self.assertRaises(KeyError):
            self.store.unarchive(7)

    def test_list_excludes_archived(self):
        a = self.store.add("A")
        b = self.store.add("B")
        self.store.archive(a.id)
        self.assertEqual([n.id for n in self.store.list()], [b.id])
        self.assertEqual([n.id for n in self.store.list(include_archived=True)],
                         [a.id, b.id])

    def test_get_delete_treat_archived_normally(self):
        note = self.store.add("T")
        self.store.archive(note.id)
        self.assertIs(self.store.get(note.id), note)
        self.store.delete(note.id)
        with self.assertRaises(KeyError):
            self.store.get(note.id)


class TagSearchTests(unittest.TestCase):
    def setUp(self):
        self.store = NoteStore()
        self.work = self.store.add("Standup notes", "chat log", tags=["work"])
        self.home = self.store.add("Errands", "work list", tags=["home"])

    def test_tag_term_matches_exact_tag(self):
        self.assertEqual([n.id for n in search(self.store, "tag:Work")],
                         [self.work.id])
        self.assertEqual([n.id for n in search(self.store, "tag:home")],
                         [self.home.id])

    def test_every_term_must_match(self):
        self.assertEqual([n.id for n in search(self.store, "tag:work work")], [])
        self.assertEqual([n.id for n in search(self.store, "work tag:home")],
                         [self.home.id])

    def test_other_terms_never_match_tags(self):
        self.assertEqual([n.id for n in search(self.store, "chat")],
                         [self.work.id])
        # "work" is only in the body of home and title nowhere; the note
        # tagged work does not contain "work" in title/body.
        self.assertNotIn(self.work.id,
                         [n.id for n in search(self.store, "work")])

    def test_bare_tag_term_raises(self):
        with self.assertRaises(ValueError):
            search(self.store, "tag:")
        with self.assertRaises(ValueError):
            search(self.store, "work tag:")

    def test_tag_term_is_exact_not_prefix(self):
        self.assertEqual([n.id for n in search(self.store, "tag:wor")], [])

    def test_archived_excluded_unless_asked(self):
        self.store.archive(self.home.id)
        self.assertEqual([n.id for n in search(self.store, "tag:home")], [])
        self.assertEqual([n.id for n in search(self.store, "tag:home",
                                               include_archived=True)],
                         [self.home.id])

    def test_archived_excluded_for_text_and_empty_query(self):
        self.store.archive(self.home.id)
        # "home" is only in home's tags, so search for a word in its body.
        self.assertEqual([n.id for n in search(self.store, "work")], [])
        self.assertEqual([n.id for n in search(self.store, "work",
                                               include_archived=True)],
                         [self.home.id])
        self.assertEqual([n.id for n in search(self.store, "")],
                         [self.work.id])
        self.assertEqual([n.id for n in search(self.store, "",
                                               include_archived=True)],
                         [self.work.id, self.home.id])

    def test_empty_query_matches_in_scope(self):
        self.assertEqual(len(search(self.store, "")), 2)


class ExportTests(unittest.TestCase):
    def setUp(self):
        self.store = NoteStore()
        self.store.add("Buy milk", "two litres", tags=["home", "errand"])
        note = self.store.add("Old", tags=["work"])
        self.store.archive(note.id)

    def test_to_json_shape(self):
        data = json.loads(to_json(self.store))
        self.assertEqual(data["version"], 2)
        self.assertEqual(len(data["notes"]), 2)  # archived included
        for note in data["notes"]:
            self.assertEqual(set(note),
                             {"id", "title", "body", "tags", "archived"})
            self.assertIsInstance(note["tags"], list)
            self.assertIsInstance(note["archived"], bool)

    def test_round_trip(self):
        text = to_json(self.store)
        loaded = from_json(text)
        self.assertEqual(to_json(loaded), text)
        by_id = {n.id: n for n in loaded.list(include_archived=True)}
        self.assertEqual(by_id[1].tags, ("home", "errand"))
        self.assertFalse(by_id[1].archived)
        self.assertEqual(by_id[2].tags, ("work",))
        self.assertTrue(by_id[2].archived)
        self.assertEqual(loaded.list(), [by_id[1]])  # archived excluded

    def test_continue_after_largest_id(self):
        loaded = from_json(to_json(self.store))
        self.assertEqual(loaded.add("next").id, 3)

    def test_accepts_version_1(self):
        text = v1_doc([{"id": 1, "title": "T", "body": "b"}])
        loaded = from_json(text)
        note = loaded.get(1)
        self.assertEqual((note.tags, note.archived), ((), False))
        self.assertEqual(loaded.add("next").id, 2)

    def test_bad_version_raises(self):
        for doc in ('{"version": 3, "notes": []}',
                    '{"notes": []}',
                    '{"version": true, "notes": []}'):
            with self.subTest(doc=doc):
                with self.assertRaises(ValueError):
                    from_json(doc)

    def test_v1_extra_key_raises(self):
        with self.assertRaises(ValueError):
            from_json(v1_doc([{"id": 1, "title": "T", "body": "b",
                               "tags": []}]))

    def test_v2_missing_new_key_raises(self):
        with self.assertRaises(ValueError):
            from_json(json.dumps({"version": 2, "notes": [
                {"id": 1, "title": "T", "body": "b", "tags": []}]}))

    def test_bad_id_raises(self):
        for bad in (0, -1, "1", 1.5, True):
            with self.subTest(bad=bad):
                doc = v1_doc([{"id": bad, "title": "T", "body": "b"}])
                with self.assertRaises(ValueError):
                    from_json(doc)

    def test_duplicate_id_raises(self):
        doc = v1_doc([{"id": 1, "title": "A", "body": ""},
                      {"id": 1, "title": "B", "body": ""}])
        with self.assertRaises(ValueError):
            from_json(doc)

    def test_bad_tags_raise(self):
        for tags in ("work", {"work": 1}, 42, ["a b"], [""], [3]):
            with self.subTest(tags=tags):
                doc = json.dumps({"version": 2, "notes": [
                    {"id": 1, "title": "T", "body": "b",
                     "tags": tags, "archived": False}]})
                with self.assertRaises(ValueError):
                    from_json(doc)

    def test_v2_tags_normalized_and_deduped(self):
        doc = json.dumps({"version": 2, "notes": [
            {"id": 1, "title": "T", "body": "b",
             "tags": [" Work ", "work", "HOME"], "archived": False}]})
        note = from_json(doc).get(1)
        self.assertEqual(note.tags, ("work", "home"))
        self.assertIsInstance(note.tags, tuple)

    def test_archived_non_bool_int_rejected(self):
        for archived in (1, 0):
            with self.subTest(archived=archived):
                doc = json.dumps({"version": 2, "notes": [
                    {"id": 1, "title": "T", "body": "b", "tags": [],
                     "archived": archived}]})
                with self.assertRaises(ValueError):
                    from_json(doc)

    def test_v1_reexport_becomes_version_2(self):
        text = v1_doc([{"id": 4, "title": "T", "body": "b"}])
        out = to_json(from_json(text))
        data = json.loads(out)
        self.assertEqual(data["version"], 2)
        self.assertEqual(data["notes"], [{"id": 4, "title": "T", "body": "b",
                                          "tags": [], "archived": False}])

    def test_continue_after_largest_sparse_id(self):
        doc = v1_doc([{"id": 5, "title": "A", "body": ""},
                      {"id": 9, "title": "B", "body": ""}])
        loaded = from_json(doc)
        self.assertEqual(loaded.add("next").id, 10)

    def test_bad_archived_raises(self):
        doc = json.dumps({"version": 2, "notes": [
            {"id": 1, "title": "T", "body": "b", "tags": [],
             "archived": "yes"}]})
        with self.assertRaises(ValueError):
            from_json(doc)

    def test_old_rules_still_enforced(self):
        with self.assertRaises(ValueError):
            from_json(v1_doc([{"id": 1, "title": "  ", "body": "b"}]))
        with self.assertRaises(ValueError):
            from_json(v1_doc([{"id": 1, "title": "T", "body": 5}]))


if __name__ == "__main__":
    unittest.main()
