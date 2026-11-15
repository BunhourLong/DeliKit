def search(store, query, include_archived=False):
    words, tags = [], []
    for term in query.lower().split():
        if term.startswith("tag:"):
            if term == "tag:":
                raise ValueError("tag: needs a name")
            tags.append(term[4:])
        else:
            words.append(term)
    found = []
    for note in store.list(include_archived=include_archived):
        text = (note.title + "\n" + note.body).lower()
        if all(w in text for w in words) and all(t in note.tags for t in tags):
            found.append(note)
    return found
