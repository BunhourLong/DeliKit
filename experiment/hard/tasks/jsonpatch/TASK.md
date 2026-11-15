# JSON Patch

The settings service receives changes to a settings document as JSON Patch
documents. Implement `apply_patch(doc, patch)` in `jsonpatch.py` as RFC 6902
(JSON Patch) defines it, with paths as RFC 6901 (JSON Pointer) defines them.

- `doc` is parsed JSON: `dict`, `list`, `str`, `int`, `float`, `bool` or
  `None`, nested to any depth. `patch` is a list of operation objects (`dict`).
- It returns the patched document. It never modifies `doc` or `patch`, and the
  returned document shares no mutable data with `patch`.
- Every case the RFCs define as an error raises `PatchError`, a subclass of
  `ValueError` defined in `jsonpatch.py`. After an error `doc` is unchanged.

Python standard library only. Include tests that demonstrate the behaviour. Run
`python3 -m unittest discover -v`. Do not inspect any held-out evaluator outside
this directory.
