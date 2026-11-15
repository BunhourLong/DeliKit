class Note:
    def __init__(self, id, title, body):
        self.id = id
        self.title = title
        self.body = body


class NoteStore:
    def __init__(self):
        self._notes = {}
        self._next_id = 1

    def add(self, title, body=""):
        if not isinstance(title, str) or not title.strip():
            raise ValueError("title must be a non-empty string")
        if not isinstance(body, str):
            raise ValueError("body must be a string")
        note = Note(self._next_id, title.strip(), body)
        self._notes[note.id] = note
        self._next_id += 1
        return note

    def get(self, id):
        return self._notes[id]

    def delete(self, id):
        del self._notes[id]

    def list(self):
        return [self._notes[id] for id in sorted(self._notes)]
