from .store import normalize_tags


def search(store, query, include_archived=False):
    """Notes whose title or body contains every whitespace-separated term,
    ignoring case, in id order. A term starting with `tag:` matches notes
    carrying exactly that (normalized) tag; other terms never match on tags.
    Every term must match. An empty query matches every note. Archived notes
    are left out unless include_archived=True."""
    tag_terms = []
    text_terms = []
    for term in query.lower().split():
        if term.startswith("tag:"):
            name = term[len("tag:"):]
            try:
                name = normalize_tags([name])[0]
            except (ValueError, IndexError):
                raise ValueError("a tag term must name a tag") from None
            tag_terms.append(name)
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
