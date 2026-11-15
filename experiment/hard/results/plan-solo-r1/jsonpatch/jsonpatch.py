"""JSON Patch (RFC 6902) with JSON Pointer paths (RFC 6901).

`apply_patch(doc, patch)` returns the patched document. Neither `doc` nor
`patch` is modified, and the result shares no mutable data with `patch`.
Every error case the RFCs define raises `PatchError` (a `ValueError`).
"""

import copy
import re

_INDEX_RE = re.compile(r"^(?:0|[1-9][0-9]*)$")
_APPEND = object()  # the "-" array token


class PatchError(ValueError):
    """Raised for any patch the RFCs define as an error."""


_OPS = {"add", "remove", "replace", "move", "copy", "test"}


def _parse_pointer(path):
    """A JSON Pointer (RFC 6901) as a list of decoded reference tokens."""
    if path == "":
        return []
    if not path.startswith("/"):
        raise PatchError("pointer must be empty or start with '/': %r" % (path,))
    tokens = []
    for token in path[1:].split("/"):
        if "~" in token:
            for i, ch in enumerate(token):
                if ch == "~" and (i + 1 == len(token) or token[i + 1] not in "01"):
                    raise PatchError("invalid '~' escape in pointer: %r" % (path,))
            token = token.replace("~1", "/").replace("~0", "~")
        tokens.append(token)
    return tokens


def _is_proper_prefix(a, b):
    return len(a) < len(b) and b[: len(a)] == a


def _array_index(token):
    """An existing array index: base-10 without leading zeros, or None."""
    if _INDEX_RE.match(token):
        return int(token)
    return None


def _walk(doc, tokens):
    """Follow all tokens, returning the container they lead to."""
    current = doc
    for token in tokens:
        if isinstance(current, dict):
            if token not in current:
                raise PatchError("member not found: %r" % (token,))
            current = current[token]
        elif isinstance(current, list):
            index = _array_index(token)
            if index is None or index >= len(current):
                raise PatchError("array index not found: %r" % (token,))
            current = current[index]
        else:
            raise PatchError("location is not a container")
    return current


def _add(doc, tokens, value):
    """Add `value` at the location; mutates and returns the new root value."""
    if not tokens:
        return value
    parent = _walk(doc, tokens[:-1])
    token = tokens[-1]
    if isinstance(parent, dict):
        parent[token] = value
        return doc
    if isinstance(parent, list):
        if token == "-":
            parent.append(value)
            return doc
        index = _array_index(token)
        if index is None or index > len(parent):
            raise PatchError("cannot add at array index %r" % (token,))
        parent.insert(index, value)
        return doc
    raise PatchError("cannot add to a non-container")


def _remove(doc, tokens):
    if not tokens:
        raise PatchError("cannot remove the whole document")
    parent = _walk(doc, tokens[:-1])
    token = tokens[-1]
    if isinstance(parent, dict):
        if token not in parent:
            raise PatchError("member not found: %r" % (token,))
        del parent[token]
        return doc
    if isinstance(parent, list):
        index = _array_index(token)
        if index is None or index >= len(parent):
            raise PatchError("cannot remove array index %r" % (token,))
        del parent[index]
        return doc
    raise PatchError("cannot remove from a non-container")


def _replace(doc, tokens, value):
    if not tokens:
        return value
    parent = _walk(doc, tokens[:-1])
    token = tokens[-1]
    if isinstance(parent, dict):
        if token not in parent:
            raise PatchError("member not found: %r" % (token,))
        parent[token] = value
        return doc
    if isinstance(parent, list):
        index = _array_index(token)
        if index is None or index >= len(parent):
            raise PatchError("cannot replace array index %r" % (token,))
        parent[index] = value
        return doc
    raise PatchError("cannot replace in a non-container")


def _get(doc, tokens):
    current = doc
    for token in tokens:
        if isinstance(current, dict):
            if token not in current:
                raise PatchError("member not found: %r" % (token,))
            current = current[token]
        elif isinstance(current, list):
            index = _array_index(token)
            if index is None or index >= len(current):
                raise PatchError("array index not found: %r" % (token,))
            current = current[index]
        else:
            raise PatchError("location is not a container")
    return current


def _json_equal(a, b):
    """Equality as JSON values: `true` is not `1`, but 1 == 1.0."""
    if isinstance(a, bool) or isinstance(b, bool):
        return isinstance(a, bool) and isinstance(b, bool) and a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return a == b
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(_json_equal(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(_json_equal(x, y) for x, y in zip(a, b))
    return type(a) is type(b) and a == b


def _apply_one(doc, operation):
    if not isinstance(operation, dict):
        raise PatchError("operation must be an object")
    op = operation.get("op")
    if not isinstance(op, str) or op not in _OPS:
        raise PatchError("unknown operation: %r" % (op,))
    path = operation.get("path")
    if not isinstance(path, str):
        raise PatchError("'path' must be a string")
    tokens = _parse_pointer(path)

    if op == "add":
        if "value" not in operation:
            raise PatchError("'add' requires a 'value'")
        return _add(doc, tokens, copy.deepcopy(operation["value"]))
    if op == "replace":
        if "value" not in operation:
            raise PatchError("'replace' requires a 'value'")
        return _replace(doc, tokens, copy.deepcopy(operation["value"]))
    if op == "remove":
        return _remove(doc, tokens)
    if op == "move" or op == "copy":
        source = operation.get("from")
        if not isinstance(source, str):
            raise PatchError("'from' must be a string")
        source_tokens = _parse_pointer(source)
        if _is_proper_prefix(source_tokens, tokens):
            raise PatchError("'from' may not be a proper prefix of 'path'")
        value = _get(doc, source_tokens)
        if op == "move":
            if source_tokens == tokens:
                return doc
            _remove(doc, source_tokens)
        return _add(doc, tokens, copy.deepcopy(value))
    # op == "test"
    if "value" not in operation:
        raise PatchError("'test' requires a 'value'")
    if not _json_equal(_get(doc, tokens), operation["value"]):
        raise PatchError("'test' failed")
    return doc


def apply_patch(doc, patch):
    """Apply an RFC 6902 patch to `doc` and return the patched document."""
    if not isinstance(patch, list) or not all(
        isinstance(operation, dict) for operation in patch
    ):
        raise PatchError("patch must be a list of operation objects")
    result = copy.deepcopy(doc)
    for operation in patch:
        result = _apply_one(result, operation)
    return result
