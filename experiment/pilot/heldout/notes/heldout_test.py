import json
import unittest
from notes.store import NoteStore
from notes.search import search
from notes.export import to_json, from_json


def doc(version, *notes):
    return json.dumps({"version": version, "notes": list(notes)})


def v2(id=1, title="t", body="", tags=(), archived=False):
    return {"id": id, "title": title, "body": body, "tags": list(tags), "archived": archived}


class HeldOut(unittest.TestCase):
    def setUp(self):
        self.store = NoteStore()

    def ids(self, notes):
        return [n.id for n in notes]

    def test_tags_normalized(self):
        note = self.store.add("a", tags=[" Work ", "HOME", "work", "home "])
        self.assertEqual(note.tags, ("work", "home"))
        self.assertIsInstance(note.tags, tuple)
        self.assertEqual(self.store.add("b").tags, ())

    def test_tags_from_any_iterable_and_not_aliased(self):
        source = ["x", "y"]
        note = self.store.add("a", tags=source)
        source.append("z")
        self.assertEqual(note.tags, ("x", "y"))
        self.assertEqual(self.store.add("b", tags=(t for t in ["P", "q"])).tags, ("p", "q"))
        self.assertEqual(self.store.add("c", tags={"only"}).tags, ("only",))

    def test_invalid_tags(self):
        for tags in ("work", [""], ["  "], ["a b"], ["a\tb"], [1], [None], ["ok", 2]):
            with self.subTest(tags=tags), self.assertRaises(ValueError):
                self.store.add("a", tags=tags)

    def test_failed_add_uses_no_id(self):
        self.store.add("first")
        for kwargs in ({"tags": ["a b"]}, {"tags": "work"}, {"tags": ["ok", 3]}):
            with self.assertRaises(ValueError):
                self.store.add("bad", **kwargs)
        self.assertEqual(self.store.add("second").id, 2)
        self.assertEqual(self.ids(self.store.list()), [1, 2])

    def test_set_tags(self):
        note = self.store.add("a", tags=["old"])
        self.store.set_tags(note.id, [" New ", "new", "Two"])
        self.assertEqual(self.store.get(note.id).tags, ("new", "two"))
        self.assertIsInstance(self.store.get(note.id).tags, tuple)
        self.store.set_tags(note.id, [])
        self.assertEqual(self.store.get(note.id).tags, ())

    def test_set_tags_failures(self):
        note = self.store.add("a", tags=["old"])
        for tags in ("abc", ["fine", "not fine"], [5]):
            with self.subTest(tags=tags), self.assertRaises(ValueError):
                self.store.set_tags(note.id, tags)
        self.assertEqual(self.store.get(note.id).tags, ("old",))
        with self.assertRaises(KeyError):
            self.store.set_tags(99, ["x"])

    def test_archive(self):
        a, b, c = (self.store.add(t) for t in "abc")
        self.assertIs(a.archived, False)
        self.store.archive(b.id)
        self.store.archive(b.id)
        self.assertIs(self.store.get(b.id).archived, True)
        self.assertEqual(self.ids(self.store.list()), [1, 3])
        self.assertEqual(self.ids(self.store.list(include_archived=True)), [1, 2, 3])
        self.store.unarchive(b.id)
        self.store.unarchive(b.id)
        self.assertIs(self.store.get(b.id).archived, False)
        self.assertEqual(self.ids(self.store.list()), [1, 2, 3])

    def test_archive_unknown_id(self):
        with self.assertRaises(KeyError):
            self.store.archive(1)
        with self.assertRaises(KeyError):
            self.store.unarchive(1)

    def test_delete_archived(self):
        note = self.store.add("a")
        self.store.archive(note.id)
        self.store.delete(note.id)
        with self.assertRaises(KeyError):
            self.store.get(note.id)
        self.assertEqual(self.store.list(include_archived=True), [])
        self.assertEqual(self.store.add("b").id, 2)

    def test_search_by_tag(self):
        self.store.add("Buy milk", tags=["Home"])
        self.store.add("Report", "milk figures", tags=["work", "urgent"])
        self.store.add("Workshop", tags=["home"])
        self.assertEqual(self.ids(search(self.store, "tag:home")), [1, 3])
        self.assertEqual(self.ids(search(self.store, "tag:WORK")), [2])
        self.assertEqual(self.ids(search(self.store, "tag:work tag:urgent")), [2])
        self.assertEqual(self.ids(search(self.store, "tag:work tag:home")), [])
        self.assertEqual(self.ids(search(self.store, "milk tag:home")), [1])
        self.assertEqual(self.ids(search(self.store, "tag:hom")), [])

    def test_text_terms_ignore_tags(self):
        self.store.add("Report", tags=["work"])
        self.store.add("Workshop")
        self.assertEqual(self.ids(search(self.store, "work")), [2])
        self.assertEqual(self.ids(search(self.store, "tag:work")), [1])

    def test_bare_tag_term(self):
        self.store.add("a")
        for query in ("tag:", "a tag:", "tag: a"):
            with self.subTest(query=query), self.assertRaises(ValueError):
                search(self.store, query)

    def test_search_and_archived(self):
        self.store.add("milk one", tags=["x"])
        self.store.add("milk two", tags=["x"])
        self.store.archive(1)
        self.assertEqual(self.ids(search(self.store, "milk")), [2])
        self.assertEqual(self.ids(search(self.store, "")), [2])
        self.assertEqual(self.ids(search(self.store, "tag:x")), [2])
        self.assertEqual(self.ids(search(self.store, "milk", include_archived=True)), [1, 2])
        self.assertEqual(self.ids(search(self.store, "tag:x", include_archived=True)), [1, 2])

    def test_export_shape(self):
        self.store.add("a", "body", tags=["X", "y"])
        self.store.add("b")
        self.store.archive(2)
        data = json.loads(to_json(self.store))
        self.assertEqual(data["version"], 2)
        self.assertEqual(data["notes"], [
            {"id": 1, "title": "a", "body": "body", "tags": ["x", "y"], "archived": False},
            {"id": 2, "title": "b", "body": "", "tags": [], "archived": True},
        ])

    def test_round_trip(self):
        self.store.add("a", "body", tags=["x", "y"])
        self.store.add("b", tags=["z"])
        self.store.add("c")
        self.store.archive(2)
        self.store.delete(1)
        text = to_json(self.store)
        loaded = from_json(text)
        self.assertEqual(to_json(loaded), text)
        self.assertEqual(self.ids(loaded.list()), [3])
        self.assertEqual(loaded.get(2).tags, ("z",))
        self.assertIs(loaded.get(2).archived, True)
        self.assertEqual(loaded.add("d").id, 4)

    def test_import_version_1(self):
        loaded = from_json(doc(1, {"id": 4, "title": "old", "body": "b"}))
        note = loaded.get(4)
        self.assertEqual((note.title, note.body, note.tags, note.archived), ("old", "b", (), False))
        self.assertEqual(loaded.add("new").id, 5)
        self.assertEqual(json.loads(to_json(loaded))["version"], 2)

    def test_version_1_keys_are_strict(self):
        for note in ({"id": 1, "title": "t", "body": "", "tags": []},
                     {"id": 1, "title": "t", "body": "", "tags": [], "archived": False},
                     {"id": 1, "title": "t"}):
            with self.subTest(note=note), self.assertRaises(ValueError):
                from_json(doc(1, note))

    def test_version_2_needs_both_keys(self):
        for missing in ("tags", "archived"):
            note = v2()
            del note[missing]
            with self.subTest(missing=missing), self.assertRaises(ValueError):
                from_json(doc(2, note))
        with self.assertRaises(ValueError):
            from_json(doc(2, {"id": 1, "title": "t", "body": ""}))

    def test_unknown_versions(self):
        for version in (0, 3, "2", None):
            with self.subTest(version=version), self.assertRaises(ValueError):
                from_json(doc(version, v2()))
        with self.assertRaises(ValueError):
            from_json(json.dumps({"notes": []}))

    def test_import_validates_tags_and_archived(self):
        bad = [dict(v2(), tags="work"), dict(v2(), tags=["a b"]), dict(v2(), tags=[""]),
               dict(v2(), tags=[1]), dict(v2(), tags=None), dict(v2(), archived=1),
               dict(v2(), archived="false"), dict(v2(), archived=None)]
        for note in bad:
            with self.subTest(note=note), self.assertRaises(ValueError):
                from_json(doc(2, note))
        loaded = from_json(doc(2, v2(tags=[" Work ", "work", "Home"])))
        self.assertEqual(loaded.get(1).tags, ("work", "home"))

    def test_import_validates_ids(self):
        for id in (0, -1, True, "1", 1.5, None):
            with self.subTest(id=id), self.assertRaises(ValueError):
                from_json(doc(2, v2(id=id)))
            with self.subTest(id=id, version=1), self.assertRaises(ValueError):
                from_json(doc(1, {"id": id, "title": "t", "body": ""}))
        with self.assertRaises(ValueError):
            from_json(doc(2, v2(id=2), v2(id=2)))
        with self.assertRaises(ValueError):
            from_json(doc(1, {"id": 2, "title": "t", "body": ""}, {"id": 2, "title": "u", "body": ""}))

    def test_import_keeps_old_rules(self):
        for text in ("nope", "[]", doc(2, "note"), json.dumps({"version": 2, "notes": {}}),
                     doc(2, v2(title="  ")), doc(2, v2(title=5)), doc(2, v2(body=None))):
            with self.subTest(text=text), self.assertRaises(ValueError):
                from_json(text)

    def test_import_keeps_ids_and_order(self):
        loaded = from_json(doc(2, v2(id=7, title="seven"), v2(id=3, title="three", archived=True)))
        self.assertEqual(self.ids(loaded.list(include_archived=True)), [3, 7])
        self.assertEqual(self.ids(loaded.list()), [7])
        self.assertEqual(loaded.add("next").id, 8)


if __name__ == "__main__":
    unittest.main(verbosity=2)
