import unittest
from notes.store import NoteStore
from notes.search import search
from notes.export import to_json, from_json


class PublicTests(unittest.TestCase):
    def setUp(self):
        self.store = NoteStore()
        self.milk = self.store.add("Buy milk", "two litres")
        self.report = self.store.add(" Report ", "send the milk figures")

    def test_add_get_delete(self):
        self.assertEqual((self.milk.id, self.report.id), (1, 2))
        self.assertEqual(self.report.title, "Report")
        self.store.delete(1)
        with self.assertRaises(KeyError):
            self.store.get(1)
        with self.assertRaises(ValueError):
            self.store.add("  ")

    def test_search(self):
        self.assertEqual([n.id for n in search(self.store, "MILK")], [1, 2])
        self.assertEqual([n.id for n in search(self.store, "milk send")], [2])
        self.assertEqual([n.id for n in search(self.store, "")], [1, 2])

    def test_export_round_trip(self):
        loaded = from_json(to_json(self.store))
        self.assertEqual([(n.id, n.title, n.body) for n in loaded.list()],
                         [(1, "Buy milk", "two litres"), (2, "Report", "send the milk figures")])
        self.assertEqual(loaded.add("next").id, 3)
        with self.assertRaises(ValueError):
            from_json("{}")


if __name__ == "__main__":
    unittest.main()
