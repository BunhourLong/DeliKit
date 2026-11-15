def normalize_tags(tags):
    """Validate and normalize an tags argument: a tuple of lowercased,
    stripped, de-duplicated tags, first occurrence kept."""
    if isinstance(tags, str):
        raise ValueError("tags must be an iterable of strings, not a string")
    normalized = []
    seen = set()
    for tag in tags:
        if not isinstance(tag, str):
            raise ValueError("each tag must be a string")
        tag = tag.strip()
        if not tag:
            raise ValueError("tag must not be empty")
        if any(ch.isspace() for ch in tag):
            raise ValueError("tag must not contain whitespace inside")
        tag = tag.lower()
        if tag not in seen:
            seen.add(tag)
            normalized.append(tag)
    return tuple(normalized)


class Note:
    def __init__(self, id, title, body, tags=(), archived=False):
        self.id = id
        self.title = title
        self.body = body
        self.tags = tuple(tags)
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
        tags = normalize_tags(tags)
        note = Note(self._next_id, title.strip(), body, tags)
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
        return [self._notes[id] for id in sorted(self._notes)
                if include_archived or not self._notes[id].archived]
