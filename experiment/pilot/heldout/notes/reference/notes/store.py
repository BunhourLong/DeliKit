def normalize_tags(tags):
    if isinstance(tags, str):
        raise ValueError("tags must be an iterable of strings, not a string")
    result = []
    for tag in tags:
        if not isinstance(tag, str):
            raise ValueError("tag must be a string")
        tag = tag.strip().lower()
        if not tag or len(tag.split()) != 1:
            raise ValueError("bad tag")
        if tag not in result:
            result.append(tag)
    return tuple(result)


class Note:
    def __init__(self, id, title, body, tags=(), archived=False):
        self.id = id
        self.title = title
        self.body = body
        self.tags = tags
        self.archived = archived


class NoteStore:
    def __init__(self):
        self._notes = {}
        self._next_id = 1

    def add(self, title, body="", tags=()):
        if not isinstance(title, str) or not title.strip():
            raise ValueError("title must be a non-empty string")
        if not isinstance(body, str):
            raise ValueError("body must be a string")
        note = Note(self._next_id, title.strip(), body, normalize_tags(tags))
        self._notes[note.id] = note
        self._next_id += 1
        return note

    def get(self, id):
        return self._notes[id]

    def delete(self, id):
        del self._notes[id]

    def set_tags(self, id, tags):
        note = self._notes[id]
        note.tags = normalize_tags(tags)

    def archive(self, id):
        self._notes[id].archived = True

    def unarchive(self, id):
        self._notes[id].archived = False

    def list(self, include_archived=False):
        notes = [self._notes[id] for id in sorted(self._notes)]
        return [n for n in notes if include_archived or not n.archived]
