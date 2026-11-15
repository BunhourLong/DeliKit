import json

from .store import Note, NoteStore, normalize_tags

_VERSION = 2
_NOTE_KEYS = {"id", "title", "body", "tags", "archived"}


def to_json(store):
    notes = [{"id": n.id, "title": n.title, "body": n.body,
              "tags": list(n.tags), "archived": n.archived}
             for n in store.list(include_archived=True)]
    return json.dumps({"version": _VERSION, "notes": notes}, sort_keys=True)


def from_json(text):
    try:
        data = json.loads(text)
    except ValueError:
        raise ValueError("not JSON") from None
    if not isinstance(data, dict):
        raise ValueError("unsupported document")
    version = data.get("version")
    if (not isinstance(version, int) or isinstance(version, bool)
            or version not in (1, _VERSION)):
        raise ValueError("unsupported document")
    if not isinstance(data.get("notes"), list):
        raise ValueError("notes must be a list")
    store = NoteStore()
    seen_ids = set()
    for item in data["notes"]:
        if not isinstance(item, dict):
            raise ValueError("bad note")
        if version == 1:
            if set(item) != {"id", "title", "body"}:
                raise ValueError("bad note")
            tags, archived = (), False
        else:
            if set(item) != _NOTE_KEYS:
                raise ValueError("bad note")
            if not isinstance(item["tags"], list):
                raise ValueError("tags must be a list")
            tags = normalize_tags(item["tags"])
            if not isinstance(item["archived"], bool):
                raise ValueError("archived must be a boolean")
            archived = item["archived"]
        note_id = item["id"]
        if not isinstance(note_id, int) or isinstance(note_id, bool) or note_id <= 0:
            raise ValueError("bad id")
        if note_id in seen_ids:
            raise ValueError("duplicate id")
        seen_ids.add(note_id)
        if not isinstance(item["title"], str) or not item["title"].strip():
            raise ValueError("bad title")
        if not isinstance(item["body"], str):
            raise ValueError("bad body")
        store._notes[note_id] = Note(note_id, item["title"].strip(), item["body"],
                                     tags, archived)
    if store._notes:
        store._next_id = max(store._notes) + 1
    return store
