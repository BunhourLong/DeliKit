def normalize_tags(tags):
    """Validate and normalize a tags argument: strip, lowercase, drop
    duplicates keeping the first. Raises ValueError for a string `tags`,
    non-string tags, empty tags, or tags containing whitespace inside."""
    if isinstance(tags, str):
        raise ValueError("tags must be an iterable of strings, not a string")
    normalized = []
    for tag in tags:
        if not isinstance(tag, str):
            raise ValueError("each tag must be a string")
        tag = tag.strip().lower()
        if not tag:
            raise ValueError("a tag must not be empty")
        if any(ch.isspace() for ch in tag):
            raise ValueError("a tag must not contain whitespace inside")
        if tag not in normalized:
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
        normalized = normalize_tags(tags)
        note = Note(self._next_id, title.strip(), body, normalized)
        self._notes[note.id] = note
        self._next_id += 1
        return note

    def get(self, id):
        return self._notes[id]

    def delete(self, id):
        del self._notes[id]

    def set_tags(self, id, tags):
        note = self._notes[id]
        normalized = normalize_tags(tags)
        note.tags = normalized

    def archive(self, id):
        self._notes[id].archived = True

    def unarchive(self, id):
        self._notes[id].archived = False

    def list(self, include_archived=False):
        return [self._notes[id] for id in sorted(self._notes)
                if include_archived or not self._notes[id].archived]
