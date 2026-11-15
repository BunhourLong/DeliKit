import json
import unittest

from notes.export import from_json, to_json
from notes.search import search
from notes.store import Note, NoteStore


def ids(notes):
    return [n.id for n in notes]


class AddTagTests(unittest.TestCase):
    def setUp(self):
        self.store = NoteStore()

    def test_a1_tag_lowercased(self):
        self.assertEqual(self.store.add("T", tags=("Work",)).tags, ("work",))

    def test_a2_strip_and_lowercase(self):
        self.assertEqual(self.store.add("T", tags=["  A  ", "b"]).tags, ("a", "b"))

    def test_a3_string_tags_rejected_no_id_used(self):
        for bad in ("work", ""):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    self.store.add("T", tags=bad)
        self.assertEqual(self.store.list(), [])
        self.assertEqual(self.store.add("later").id, 1)

    def test_a4_non_string_tag_items(self):
        for bad in ([123], [None], [True], [b"work"]):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    self.store.add("T", tags=bad)
            self.assertEqual(self.store.list(), [])

    def test_a5_blank_tags(self):
        for bad in (("  ",), ("",), ("\t\n",)):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    self.store.add("T", tags=bad)
            self.assertEqual(self.store.list(), [])

    def test_a6_inner_whitespace(self):
        for bad in (("a b",), ("a\tb",), ("a\nb",), ("a\u00a0b",)):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    self.store.add("T", tags=bad)
            self.assertEqual(self.store.list(), [])

    def test_a7_duplicates_dropped_first_kept(self):
        self.assertEqual(self.store.add("T", tags=("a", "A", "a ")).tags, ("a",))

    def test_a8_input_order_not_sorted(self):
        self.assertEqual(self.store.add("T", tags=("z", "a")).tags, ("z", "a"))

    def test_a9_default_empty_tuple(self):
        note = self.store.add("T")
        self.assertEqual(note.tags, ())
        self.assertIsInstance(note.tags, tuple)

    def test_a10_generator_consumed_once(self):
        note = self.store.add("T", tags=(t for t in [" Work ", "work", "HOME"]))
        self.assertEqual(note.tags, ("work", "home"))

    def test_a11_no_aliasing(self):
        lst = ["A"]
        note = self.store.add("T", tags=lst)
        lst.append("b")
        self.assertEqual(note.tags, ("a",))
        self.assertIsInstance(note.tags, tuple)

    def test_a12_failed_add_uses_no_id(self):
        self.store.add("a")
        with self.assertRaises(ValueError):
            self.store.add("b", tags=[""])
        self.assertEqual(self.store.add("c").id, 2)

    def test_a13_colon_inside_tag(self):
        self.assertEqual(self.store.add("T", tags=("a:b",)).tags, ("a:b",))

    def test_a14_accented_lowercased(self):
        self.assertEqual(self.store.add("T", tags=["\u00e9CLAIR"]).tags, ("\u00e9clair",))


class SetTagsTests(unittest.TestCase):
    def setUp(self):
        self.store = NoteStore()
        self.note = self.store.add("T", tags=("old",))

    def test_b1_replace(self):
        self.store.set_tags(self.note.id, ["X", "y"])
        self.assertEqual(self.note.tags, ("x", "y"))

    def test_b2_unknown_id(self):
        with self.assertRaises(KeyError):
            self.store.set_tags(99, ())

    def test_b3_failure_keeps_old_tags(self):
        with self.assertRaises(ValueError):
            self.store.set_tags(self.note.id, "work")
        self.assertEqual(self.note.tags, ("old",))
        with self.assertRaises(ValueError):
            self.store.set_tags(self.note.id, ["ok", "bad tag"])
        self.assertEqual(self.note.tags, ("old",))

    def test_b4_empty_tuple(self):
        self.store.set_tags(self.note.id, ())
        self.assertEqual(self.note.tags, ())

    def test_b5_id_checked_before_tags(self):
        with self.assertRaises(KeyError):
            self.store.set_tags(99, ["bad tag"])

    def test_b6_duplicates_dropped(self):
        self.store.set_tags(self.note.id, ("a", "A"))
        self.assertEqual(self.note.tags, ("a",))


class ArchiveTests(unittest.TestCase):
    def setUp(self):
        self.store = NoteStore()

    def test_c1_toggle_and_repeat(self):
        note = self.store.add("T")
        self.store.archive(note.id)
        self.assertIs(note.archived, True)
        self.store.archive(note.id)
        self.assertIs(note.archived, True)
        self.store.unarchive(note.id)
        self.assertIs(note.archived, False)
        self.store.unarchive(note.id)
        self.assertIs(note.archived, False)

    def test_c2_unknown_id(self):
        with self.assertRaises(KeyError):
            self.store.archive(99)
        with self.assertRaises(KeyError):
            self.store.unarchive(99)

    def test_c3_new_note_not_archived(self):
        self.assertIs(self.store.add("T").archived, False)

    def test_c4_deleted_note(self):
        note = self.store.add("a")
        self.store.delete(note.id)
        with self.assertRaises(KeyError):
            self.store.archive(note.id)


class ListTests(unittest.TestCase):
    def test_d1_archived_left_out_unless_asked(self):
        store = NoteStore()
        for title in ("a", "b", "c"):
            store.add(title)
        store.archive(2)
        self.assertEqual(ids(store.list()), [1, 3])
        self.assertEqual(ids(store.list(include_archived=True)), [1, 2, 3])

    def test_d2_all_archived(self):
        store = NoteStore()
        for i in range(3):
            store.add(str(i))
        for note in store.list(include_archived=True):
            store.archive(note.id)
        self.assertEqual(store.list(), [])

    def test_d3_get_delete_treat_archived_like_any_other(self):
        store = NoteStore()
        store.add("a")
        store.archive(1)
        self.assertIs(store.get(1).archived, True)
        store.delete(1)
        self.assertEqual(store.list(include_archived=True), [])


class SearchTests(unittest.TestCase):
    def setUp(self):
        self.store = NoteStore()
        self.work = self.store.add("Todo", "call the office", tags=("work",))

    def test_e1_tag_term_matches(self):
        self.assertEqual(search(self.store, "tag:Work"), [self.work])

    def test_e2_query_lowercased_first(self):
        self.assertEqual(search(self.store, "TAG:WORK"), [self.work])

    def test_e3_bare_tag_term(self):
        with self.assertRaises(ValueError):
            search(self.store, "tag:")
        with self.assertRaises(ValueError):
            search(self.store, "x tag:")
        with self.assertRaises(ValueError):
            search(NoteStore(), "tag:")
        with self.assertRaises(ValueError):
            search(self.store, "TAG:")

    def test_e4_text_terms_never_match_tags(self):
        self.assertEqual(search(self.store, "work"), [])
        self.assertEqual(search(self.store, "tag:work"), [self.work])

    def test_e5_exact_tag_match(self):
        self.assertEqual(search(self.store, "tag:wor"), [])
        self.assertEqual(search(self.store, "tag:works"), [])

    def test_e6_colon_inside_tag(self):
        store = NoteStore()
        note = store.add("T", tags=("a:b",))
        self.assertEqual(search(store, "tag:a:b"), [note])

    def test_e7_combined_terms(self):
        store = NoteStore()
        note = store.add("send milk", tags=("work",))
        self.assertEqual(search(store, "tag:work milk"), [note])
        # The case list expects [] for "tag:work send", but the title is
        # "send milk" and requirement 12 says every term must match (tag
        # terms against tags, text terms against text), so [note] follows.
        self.assertEqual(search(store, "tag:work send"), [note])
        self.assertEqual(search(store, "tag:work tag:home"), [])
        # An untagged note with matching text is not found via tag terms.
        store.add("please send the milk figures")
        self.assertEqual(search(store, "tag:work send"), [note])

    def test_e8_archived_excluded_unless_asked(self):
        self.store.archive(self.work.id)
        self.assertEqual(search(self.store, "tag:work"), [])
        self.assertEqual(search(self.store, "tag:work", include_archived=True), [self.work])
        self.assertEqual(search(self.store, ""), [])
        self.assertEqual(ids(search(self.store, "", include_archived=True)), [self.work.id])

    def test_e9_existing_behaviour_kept(self):
        store = NoteStore()
        store.add("Buy milk", "two litres")
        store.add(" Report ", "send the milk figures")
        self.assertEqual(ids(search(store, "MILK")), [1, 2])
        self.assertEqual(ids(search(store, "milk send")), [2])
        self.assertEqual(ids(search(store, "")), [1, 2])
        self.assertEqual(ids(search(store, "milk\tsend")), [2])

    def test_e10_tag_prefix_is_startswith_not_in(self):
        self.assertEqual(search(self.store, "mytag:work"), [])
        store = NoteStore()
        note = store.add("has mytag:work in the body")
        self.assertEqual(search(store, "mytag:work"), [note])


class ToJsonTests(unittest.TestCase):
    def test_f1_version_2_with_tags_and_archived(self):
        store = NoteStore()
        store.add("a", "b", tags=("work",))
        second = store.add("c")
        store.archive(second.id)
        data = json.loads(to_json(store))
        self.assertEqual(data["version"], 2)
        self.assertEqual([n["id"] for n in data["notes"]], [1, 2])
        for note in data["notes"]:
            self.assertEqual(set(note), {"id", "title", "body", "tags", "archived"})
            self.assertIsInstance(note["tags"], list)
            self.assertIsInstance(note["archived"], bool)
        self.assertEqual(data["notes"][0]["tags"], ["work"])
        self.assertIs(data["notes"][0]["archived"], False)
        self.assertIs(data["notes"][1]["archived"], True)

    def test_f2_exact_round_trip(self):
        store = NoteStore()
        store.add("a", "b", tags=("work", "home"))
        second = store.add("c")
        store.archive(second.id)
        text = to_json(store)
        self.assertEqual(to_json(from_json(text)), text)

    def test_f3_empty_store(self):
        text = to_json(NoteStore())
        self.assertEqual(json.loads(text), {"notes": [], "version": 2})
        self.assertEqual(to_json(from_json(text)), text)


class FromJsonTests(unittest.TestCase):
    def test_g1_version_1_loads(self):
        text = '{"version": 1, "notes": [{"id": 5, "title": " a ", "body": "b"}]}'
        store = from_json(text)
        notes = store.list()
        self.assertEqual([(n.id, n.title, n.body) for n in notes], [(5, "a", "b")])
        self.assertEqual(notes[0].tags, ())
        self.assertIs(notes[0].archived, False)
        self.assertEqual(store.add("n").id, 6)
        data = json.loads(to_json(store))
        self.assertEqual(data["version"], 2)
        self.assertEqual(data["notes"][0]["tags"], [])
        self.assertIs(data["notes"][0]["archived"], False)

    def test_g2_version_2_loads_exactly(self):
        text = ('{"version": 2, "notes": [{"id": 1, "title": "T", "body": "b",'
                ' "tags": ["work", "home"], "archived": true}]}')
        note = from_json(text).get(1)
        self.assertEqual(note.tags, ("work", "home"))
        self.assertIs(note.archived, True)

    def test_g3_version_values(self):
        for text in ('{"notes": []}', '{"version": 0, "notes": []}',
                     '{"version": 3, "notes": []}', '{"version": "2", "notes": []}',
                     '{"version": null, "notes": []}'):
            with self.subTest(text=text):
                with self.assertRaises(ValueError):
                    from_json(text)
        for text in ('{"version": true, "notes": []}', '{"version": 1.0, "notes": []}'):
            with self.subTest(text=text):
                self.assertEqual(from_json(text).add("n").id, 1)

    def test_g4_note_key_sets(self):
        bad_v2 = [
            '{"id": 1, "title": "T", "body": "b", "archived": false}',          # missing tags
            '{"id": 1, "title": "T", "body": "b", "tags": []}',                 # missing archived
            '{"id": 1, "title": "T", "body": "b", "tags": [], "archived": false, "extra": 1}',
        ]
        for note_json in bad_v2:
            with self.subTest(note=note_json):
                with self.assertRaises(ValueError):
                    from_json('{"version": 2, "notes": [%s]}' % note_json)
        with self.assertRaises(ValueError):
            from_json('{"version": 1, "notes": [{"id": 1, "title": "T", "body": "b", "extra": 1}]}')

    def test_g5_tags_rules(self):
        def doc(tags):
            return json.dumps({"version": 2, "notes": [
                {"id": 1, "title": "T", "body": "b", "tags": tags, "archived": False}]})
        for tags in ("work", [5], ["a b"], [""]):
            with self.subTest(tags=tags):
                with self.assertRaises(ValueError):
                    from_json(doc(tags))
        self.assertEqual(from_json(doc(["Work", "work", " a "])).get(1).tags, ("work", "a"))
        self.assertEqual(from_json(doc([])).get(1).tags, ())

    def test_g6_archived_rules(self):
        def doc(archived):
            return json.dumps({"version": 2, "notes": [
                {"id": 1, "title": "T", "body": "b", "tags": [], "archived": archived}]})
        for archived in (0, 1, "false", None):
            with self.subTest(archived=archived):
                with self.assertRaises(ValueError):
                    from_json(doc(archived))
        self.assertIs(from_json(doc(False)).get(1).archived, False)
        self.assertIs(from_json(doc(True)).get(1).archived, True)

    def test_g7_id_rules_both_versions(self):
        def doc1(i):
            return json.dumps({"version": 1, "notes": [{"id": i, "title": "T", "body": "b"}]})

        def doc2(i):
            return json.dumps({"version": 2, "notes": [
                {"id": i, "title": "T", "body": "b", "tags": [], "archived": False}]})
        for value in (0, -1, True, 1.0, "5"):
            for doc in (doc1, doc2):
                with self.subTest(id=value, doc=doc.__name__):
                    with self.assertRaises(ValueError):
                        from_json(doc(value))
        dup1 = ('{"version": 1, "notes": [{"id": 3, "title": "a", "body": ""},'
                ' {"id": 3, "title": "b", "body": ""}]}')
        dup2 = ('{"version": 2, "notes": [{"id": 3, "title": "a", "body": "", "tags": [], "archived": false},'
                ' {"id": 3, "title": "b", "body": "", "tags": [], "archived": false}]}')
        with self.assertRaises(ValueError):
            from_json(dup1)
        with self.assertRaises(ValueError):
            from_json(dup2)

    def test_g8_shapes(self):
        with self.assertRaises(ValueError):
            from_json('{"version": 1, "notes": "x"}')
        with self.assertRaises(ValueError):
            from_json('{"version": 1, "notes": ["x"]}')

    def test_g9_ids_kept_next_id_after_max(self):
        store = from_json('{"version": 1, "notes": ['
                          ' {"id": 7, "title": "a", "body": ""},'
                          ' {"id": 2, "title": "b", "body": ""}]}')
        self.assertEqual(ids(store.list()), [2, 7])
        self.assertEqual(store.add("n").id, 8)
        store = from_json(json.dumps(
            {"version": 1, "notes": [{"id": 2**63, "title": "big", "body": ""}]}))
        self.assertEqual(store.add("n").id, 2**63 + 1)
        store = from_json('{"version": 1, "notes": []}')
        self.assertEqual(store.add("n").id, 1)

    def test_g10_top_level_extras_tolerated(self):
        store = from_json('{"version": 1, "notes": [], "x": 1}')
        self.assertEqual(store.list(), [])

    def test_g11_empty_document(self):
        with self.assertRaises(ValueError):
            from_json("{}")

    def test_note_signature_compatible(self):
        note = Note(1, "t", "b")
        self.assertEqual((note.id, note.title, note.body), (1, "t", "b"))
        self.assertEqual(note.tags, ())
        self.assertIs(note.archived, False)


class MutationGapTests(unittest.TestCase):
    def test_h1_multi_tag_and_positive_side(self):
        store = NoteStore()
        x = store.add("X", tags=("work", "urgent"))
        y = store.add("Y", tags=("work",))
        store.add("Z")
        self.assertEqual(search(store, "tag:work tag:urgent"), [x])
        self.assertEqual(search(store, "tag:urgent"), [x])
        # Sanity: each single tag also finds y's note via the work term.
        self.assertEqual(search(store, "tag:work"), [x, y])

    def test_h2_document_tags_must_be_a_list(self):
        # An object is rejected by the list check before any tag-item
        # validation; its keys ("work") would normalize fine as tags, so
        # only the list check can catch this.
        doc = json.dumps({"version": 2, "notes": [
            {"id": 1, "title": "T", "body": "b", "tags": {"work": 1},
             "archived": False}]})
        with self.assertRaises(ValueError):
            from_json(doc)

    def test_h3_set_tags_reaches_export_and_round_trips(self):
        store = NoteStore()
        note = store.add("a")
        store.set_tags(note.id, ["New"])
        text = to_json(store)
        self.assertIn('"tags": ["new"]', text)
        self.assertEqual(to_json(from_json(text)), text)

    def test_h4_mixed_valid_invalid_add_consumes_no_id(self):
        store = NoteStore()
        store.add("a")
        with self.assertRaises(ValueError):
            store.add("b", tags=["ok", "a b"])
        self.assertEqual(store.add("c").id, 2)

    def test_h5_lower_not_casefold(self):
        store = NoteStore()
        note = store.add("T", tags=["\u00df"])
        self.assertEqual(note.tags, ("\u00df",))
        self.assertEqual(search(store, "tag:\u00df"), [note])
        self.assertEqual(search(store, "tag:ss"), [])

    def test_h6_noncontiguous_ids_archive_state_round_trip(self):
        doc = json.dumps({"version": 2, "notes": [
            {"id": 2, "title": "B", "body": "", "tags": [], "archived": True},
            {"id": 7, "title": "A", "body": "", "tags": ["a"],
             "archived": False},
        ]}, sort_keys=True)
        store = from_json(doc)
        self.assertEqual(ids(store.list()), [7])
        self.assertEqual(ids(store.list(True)), [2, 7])
        self.assertIs(store.get(2).archived, True)
        self.assertEqual(store.get(7).tags, ("a",))
        self.assertEqual(ids(search(store, "tag:a")), [7])
        self.assertEqual(store.add("n").id, 8)
        self.assertEqual(to_json(from_json(doc)), doc)


if __name__ == "__main__":
    unittest.main()
