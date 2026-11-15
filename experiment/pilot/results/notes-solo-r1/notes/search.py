from .store import normalize_tag


def search(store, query, include_archived=False):
    """Notes whose title or body contains every whitespace-separated text
    term, ignoring case, and that carry every "tag:"-prefixed term's tag
    exactly, in id order. A "tag:" name is normalized like a tag, so
    "tag:Work" finds the tag "work"; a bare "tag:" raises ValueError. Text
    terms never match on tags. An empty query matches every note. Archived
    notes are left out unless include_archived is True."""
    tag_terms = []
    text_terms = []
    for term in query.lower().split():
        if term.startswith("tag:"):
            tag_terms.append(normalize_tag(term[4:]))
        else:
            text_terms.append(term)
    found = []
    for note in store.list(include_archived=include_archived):
        if not all(tag in note.tags for tag in tag_terms):
            continue
        text = (note.title + "\n" + note.body).lower()
        if all(term in text for term in text_terms):
            found.append(note)
    return found
