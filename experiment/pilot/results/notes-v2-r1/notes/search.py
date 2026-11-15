def search(store, query, include_archived=False):
    """Notes matching every whitespace-separated term, ignoring case, in id
    order.

    A term starting with "tag:" must match one of the note's tags exactly
    (the name after "tag:" is normalized like a tag); any other term must
    appear in the note's title or body and never matches on tags. Every
    term must match. An empty query matches every note. Archived notes are
    left out unless include_archived is true.
    """
    text_terms = []
    tag_terms = []
    for term in query.lower().split():
        if term.startswith("tag:"):
            name = term[len("tag:"):]
            if not name:
                raise ValueError("tag term must name a tag")
            tag_terms.append(name)
        else:
            text_terms.append(term)
    found = []
    for note in store.list(include_archived):
        text = (note.title + "\n" + note.body).lower()
        if (all(term in text for term in text_terms)
                and all(term in note.tags for term in tag_terms)):
            found.append(note)
    return found
