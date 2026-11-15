import json

from .store import Note, NoteStore, normalize_tags

_NOTE_KEYS_V1 = {"id", "title", "body"}
_NOTE_KEYS_V2 = {"id", "title", "body", "tags", "archived"}


def to_json(store):
    notes = [{"id": n.id, "title": n.title, "body": n.body,
              "tags": list(n.tags), "archived": n.archived}
             for n in store.list(include_archived=True)]
    return json.dumps({"version": 2, "notes": notes}, sort_keys=True)


def from_json(text):
    try:
        data = json.loads(text)
    except ValueError:
        raise ValueError("not JSON") from None
    if not isinstance(data, dict):
        raise ValueError("unsupported document")
    version = data.get("version")
    if version not in (1, 2):
        raise ValueError("unsupported document")
    if not isinstance(data.get("notes"), list):
        raise ValueError("notes must be a list")
    store = NoteStore()
    for item in data["notes"]:
        if not isinstance(item, dict):
            raise ValueError("bad note")
        if version == 1:
            if set(item) != _NOTE_KEYS_V1:
                raise ValueError("bad note")
            tags, archived = (), False
        else:
            if set(item) != _NOTE_KEYS_V2:
                raise ValueError("bad note")
            if not isinstance(item["tags"], list):
                raise ValueError("tags must be a list")
            tags = normalize_tags(item["tags"])
            archived = item["archived"]
            if not isinstance(archived, bool):
                raise ValueError("archived must be a boolean")
        id = item["id"]
        if isinstance(id, bool) or not isinstance(id, int) or id <= 0:
            raise ValueError("id must be a positive int")
        if id in store._notes:
            raise ValueError("duplicate id")
        if not isinstance(item["title"], str) or not item["title"].strip():
            raise ValueError("bad title")
        if not isinstance(item["body"], str):
            raise ValueError("bad body")
        store._notes[id] = Note(id, item["title"].strip(), item["body"],
                                tags, archived)
    if store._notes:
        store._next_id = max(store._notes) + 1
    return store
