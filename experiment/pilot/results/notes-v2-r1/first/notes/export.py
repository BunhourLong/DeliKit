import json

from .store import Note, NoteStore, normalize_tags


def to_json(store):
    notes = [{"id": n.id, "title": n.title, "body": n.body,
              "tags": list(n.tags), "archived": n.archived}
             for n in store.list(include_archived=True)]
    return json.dumps({"version": 2, "notes": notes}, sort_keys=True)


def _valid_id(id):
    return isinstance(id, int) and not isinstance(id, bool) and id > 0


def from_json(text):
    try:
        data = json.loads(text)
    except ValueError:
        raise ValueError("not JSON") from None
    if not isinstance(data, dict) or data.get("version") not in (1, 2):
        raise ValueError("unsupported document")
    if not isinstance(data.get("notes"), list):
        raise ValueError("notes must be a list")
    version = data["version"]
    keys = {"id", "title", "body"}
    if version == 2:
        keys = keys | {"tags", "archived"}
    store = NoteStore()
    for item in data["notes"]:
        if not isinstance(item, dict) or set(item) != keys:
            raise ValueError("bad note")
        if not _valid_id(item["id"]):
            raise ValueError("bad id")
        if item["id"] in store._notes:
            raise ValueError("duplicate id")
        if not isinstance(item["title"], str) or not item["title"].strip():
            raise ValueError("bad title")
        if not isinstance(item["body"], str):
            raise ValueError("bad body")
        if version == 2:
            if not isinstance(item["tags"], list):
                raise ValueError("tags must be a list")
            if not isinstance(item["archived"], bool):
                raise ValueError("archived must be a boolean")
            tags = normalize_tags(item["tags"])
            archived = item["archived"]
        else:
            tags, archived = (), False
        store._notes[item["id"]] = Note(
            item["id"], item["title"].strip(), item["body"], tags, archived)
    if store._notes:
        store._next_id = max(store._notes) + 1
    return store
