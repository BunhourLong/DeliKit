def search(store, query):
    """Notes whose title or body contains every whitespace-separated term,
    ignoring case, in id order. An empty query matches every note."""
    terms = query.lower().split()
    found = []
    for note in store.list():
        text = (note.title + "\n" + note.body).lower()
        if all(term in text for term in terms):
            found.append(note)
    return found
