import json

from .store import Note, NoteStore


def to_json(store):
    notes = [{"id": n.id, "title": n.title, "body": n.body} for n in store.list()]
    return json.dumps({"version": 1, "notes": notes}, sort_keys=True)


def from_json(text):
    try:
        data = json.loads(text)
    except ValueError:
        raise ValueError("not JSON") from None
    if not isinstance(data, dict) or data.get("version") != 1:
        raise ValueError("unsupported document")
    if not isinstance(data.get("notes"), list):
        raise ValueError("notes must be a list")
    store = NoteStore()
    for item in data["notes"]:
        if not isinstance(item, dict) or set(item) != {"id", "title", "body"}:
            raise ValueError("bad note")
        if not isinstance(item["title"], str) or not item["title"].strip():
            raise ValueError("bad title")
        if not isinstance(item["body"], str):
            raise ValueError("bad body")
        store._notes[item["id"]] = Note(item["id"], item["title"].strip(), item["body"])
    if store._notes:
        store._next_id = max(store._notes) + 1
    return store
