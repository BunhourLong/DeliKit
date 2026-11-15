import json

from .store import Note, NoteStore, normalize_tags

_KEYS = {1: {"id", "title", "body"}, 2: {"id", "title", "body", "tags", "archived"}}


def to_json(store):
    notes = [{"id": n.id, "title": n.title, "body": n.body, "tags": list(n.tags),
              "archived": n.archived} for n in store.list(include_archived=True)]
    return json.dumps({"version": 2, "notes": notes}, sort_keys=True)


def from_json(text):
    try:
        data = json.loads(text)
    except ValueError:
        raise ValueError("not JSON") from None
    if not isinstance(data, dict):
        raise ValueError("unsupported document")
    version = data.get("version")
    if isinstance(version, bool) or version not in (1, 2):
        raise ValueError("unsupported version")
    if not isinstance(data.get("notes"), list):
        raise ValueError("notes must be a list")
    store = NoteStore()
    for item in data["notes"]:
        if not isinstance(item, dict) or set(item) != _KEYS[version]:
            raise ValueError("bad note")
        id = item["id"]
        if isinstance(id, bool) or not isinstance(id, int) or id < 1 or id in store._notes:
            raise ValueError("bad id")
        if not isinstance(item["title"], str) or not item["title"].strip():
            raise ValueError("bad title")
        if not isinstance(item["body"], str):
            raise ValueError("bad body")
        tags, archived = (), False
        if version == 2:
            if not isinstance(item["tags"], list) or not isinstance(item["archived"], bool):
                raise ValueError("bad tags or archived")
            tags, archived = normalize_tags(item["tags"]), item["archived"]
        store._notes[id] = Note(id, item["title"].strip(), item["body"], tags, archived)
    if store._notes:
        store._next_id = max(store._notes) + 1
    return store
