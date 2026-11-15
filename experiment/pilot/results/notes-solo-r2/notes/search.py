def search(store, query, include_archived=False):
    """Notes whose title or body contains every whitespace-separated term,
    ignoring case, in id order. An empty query matches every note. A term
    starting with "tag:" matches notes having exactly that tag; the name
    after "tag:" is normalized like a tag. A bare "tag:" raises ValueError.
    Plain terms never match on tags. Archived notes are left out unless
    include_archived is True."""
    text_terms = []
    tag_terms = []
    for term in query.lower().split():
        if term.startswith("tag:"):
            name = term[4:].strip()
            if not name:
                raise ValueError("bare tag: term")
            tag_terms.append(name)
        else:
            text_terms.append(term)
    found = []
    for note in store.list(include_archived=include_archived):
        text = (note.title + "\n" + note.body).lower()
        if not all(term in text for term in text_terms):
            continue
        if not all(name in note.tags for name in tag_terms):
            continue
        found.append(note)
    return found
