# Notes: tags and archiving

The `notes` package is an in-memory note store with search and JSON export:
`notes/store.py`, `notes/search.py`, `notes/export.py`. Read them first. Add
tags and archiving across all three modules. Keep the module paths, the existing
names and the existing behaviour except where this task changes it;
`test_public.py` must keep passing. Standard library only.

## Store (`notes/store.py`)

- `add(title, body="", tags=())`. `tags` is an iterable of strings, but not
  itself a string (`tags="work"` raises `ValueError`). Each tag is stripped of
  surrounding whitespace and lowercased. A tag that is not a `str`, is empty
  after stripping, or contains whitespace inside raises `ValueError`. Duplicates
  after normalization are dropped, keeping the first. `note.tags` is a `tuple`
  in that order.
- A failed `add` changes nothing; in particular it uses up no id.
- `set_tags(id, tags)` replaces a note's tags under the same rules. An unknown
  id raises `KeyError`. A failed call leaves the old tags.
- `archive(id)` and `unarchive(id)` set `note.archived` to `True` or `False`.
  Repeating either is harmless. An unknown id raises `KeyError`. A new note is
  not archived.
- `list(include_archived=False)` leaves archived notes out unless asked. `get`
  and `delete` treat archived notes like any other.

## Search (`notes/search.py`)

- `search(store, query, include_archived=False)`.
- A term that starts with `tag:` matches notes that have exactly that tag; the
  name after `tag:` is normalized like a tag, so `tag:Work` finds the tag
  `work`. A bare `tag:` raises `ValueError`.
- Other terms work as before and never match on tags: a note tagged `work`
  whose title and body do not contain "work" is not found by `work`.
- Every term must match. Archived notes are left out unless
  `include_archived=True`.

## Export (`notes/export.py`)

- `to_json` writes `"version": 2`, and every note also has `"tags"` (a list)
  and `"archived"` (a boolean).
- `from_json` accepts both versions. Version 1 notes have exactly the keys they
  have today and load with no tags, not archived. Version 2 notes must have
  `"tags"` and `"archived"`. Any other version raises `ValueError`.
- In a document, `"tags"` must be a list and follows the same rules as `add`;
  `"archived"` must be a boolean; `"id"` must be a positive `int` (not a
  `bool`) and must not repeat. A document that breaks any rule, old or new,
  raises `ValueError`.
- Loading keeps the ids. Notes added afterwards continue after the largest id.
- `to_json(from_json(text)) == text` for any `text` produced by `to_json`.

Include tests that demonstrate the behaviour. Run
`python3 -m unittest discover -v`. Do not inspect files outside this directory.
