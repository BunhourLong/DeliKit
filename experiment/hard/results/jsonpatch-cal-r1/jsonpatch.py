"""RFC 6902 JSON Patch applied to documents addressed by RFC 6901 JSON Pointers."""

import copy

__all__ = ["PatchError", "apply_patch"]


class PatchError(ValueError):
    """Raised for every error case defined by RFC 6902 and RFC 6901."""


_DIGITS = frozenset("0123456789")
_OPERATIONS = frozenset(("add", "remove", "replace", "move", "copy", "test"))
_VALUE_OPS = frozenset(("add", "replace", "test"))
_FROM_OPS = frozenset(("move", "copy"))


def _deep(value):
    return copy.deepcopy(value)


def _parse_pointer(pointer):
    """Split an RFC 6901 JSON Pointer into its unescaped reference tokens."""
    if not isinstance(pointer, str):
        raise PatchError("JSON Pointer must be a string")
    if pointer == "":
        return []
    if not pointer.startswith("/"):
        raise PatchError("JSON Pointer must start with '/': " + repr(pointer))
    return [_unescape_token(token) for token in pointer.split("/")[1:]]


def _unescape_token(token):
    if "~" not in token:
        return token
    chars = []
    i = 0
    while i < len(token):
        if token[i] == "~":
            if i + 1 >= len(token) or token[i + 1] not in "01":
                raise PatchError(
                    "invalid '~' escape in JSON Pointer token: " + repr(token)
                )
            chars.append("/" if token[i + 1] == "1" else "~")
            i += 2
        else:
            chars.append(token[i])
            i += 1
    return "".join(chars)


def _parse_array_index(token, allow_dash=False):
    """Parse a reference token as an RFC 6901 array index."""
    if allow_dash and token == "-":
        return "-"
    if not token or not all(char in _DIGITS for char in token):
        raise PatchError("invalid array index: " + repr(token))
    if len(token) > 1 and token[0] == "0":
        raise PatchError("array index has a leading zero: " + repr(token))
    return int(token)


def _step(value, token):
    """Descend one level from ``value`` along the reference token ``token``."""
    if isinstance(value, dict):
        if token not in value:
            raise PatchError("no member " + repr(token) + " at the target location")
        return value[token]
    if isinstance(value, list):
        index = _parse_array_index(token)
        if index >= len(value):
            raise PatchError("array index " + repr(token) + " is out of range")
        return value[index]
    raise PatchError("cannot address a member of a scalar value")


def _resolve(doc, tokens):
    value = doc
    for token in tokens:
        value = _step(value, token)
    return value


def _resolve_parent(doc, tokens):
    """Return ``(parent, final_token)`` for a non-root pointer."""
    parent = doc
    for token in tokens[:-1]:
        parent = _step(parent, token)
    return parent, tokens[-1]


def _json_equal(a, b):
    """Equality per the JSON data model: true != 1, 1 == 1.0."""
    if isinstance(a, bool) or isinstance(b, bool):
        return isinstance(a, bool) and isinstance(b, bool) and a == b
    if isinstance(a, dict):
        return (
            isinstance(b, dict)
            and len(a) == len(b)
            and all(key in b and _json_equal(b[key], item) for key, item in a.items())
        )
    if isinstance(a, list):
        return (
            isinstance(b, list)
            and len(a) == len(b)
            and all(_json_equal(x, y) for x, y in zip(a, b))
        )
    if isinstance(b, (dict, list)):
        return False
    return a == b


def _add(parent, token, value):
    """Apply 'add' of ``value`` at ``(parent, token)`` (RFC 6902 section 4.1)."""
    if isinstance(parent, dict):
        parent[token] = _deep(value)
        return
    if isinstance(parent, list):
        index = _parse_array_index(token, allow_dash=True)
        if index == "-" or index == len(parent):
            parent.append(_deep(value))
        elif index > len(parent):
            raise PatchError("array index " + repr(token) + " is out of range")
        else:
            parent.insert(index, _deep(value))
        return
    raise PatchError("cannot 'add' a member of a scalar value")


def _remove(parent, token):
    """Apply 'remove' at ``(parent, token)`` (RFC 6902 section 4.2)."""
    if isinstance(parent, dict):
        if token not in parent:
            raise PatchError("no member " + repr(token) + " at the target location")
        del parent[token]
        return
    if isinstance(parent, list):
        index = _parse_array_index(token)
        if index >= len(parent):
            raise PatchError("array index " + repr(token) + " is out of range")
        del parent[index]
        return
    raise PatchError("cannot 'remove' a member of a scalar value")


def _replace(parent, token, value):
    """Apply 'replace' of ``value`` at ``(parent, token)`` (RFC 6902 section 4.3)."""
    if isinstance(parent, dict):
        if token not in parent:
            raise PatchError("'replace' target does not exist: " + repr(token))
        parent[token] = _deep(value)
        return
    if isinstance(parent, list):
        index = _parse_array_index(token)
        if index >= len(parent):
            raise PatchError("'replace' target does not exist: " + repr(token))
        parent[index] = _deep(value)
        return
    raise PatchError("cannot 'replace' a member of a scalar value")


def _is_descendant(doc, from_tokens, path_tokens):
    """True if ``path_tokens`` addresses a value strictly inside ``from_tokens``."""
    if len(path_tokens) <= len(from_tokens):
        return False
    if path_tokens[: len(from_tokens)] != from_tokens:
        return False
    target = _resolve(doc, from_tokens)
    if isinstance(target, dict):
        return True
    if isinstance(target, list):
        try:
            _parse_array_index(path_tokens[len(from_tokens)])
        except PatchError:
            return False
        return True
    return False


def apply_patch(doc, patch):
    """Apply an RFC 6902 JSON Patch ``patch`` to ``doc``.

    Returns the patched document. ``doc`` and ``patch`` are never modified,
    and the result shares no mutable data with ``patch``. Every error case
    the RFCs define raises :class:`PatchError`, leaving ``doc`` unchanged.
    """
    if not isinstance(patch, list):
        raise PatchError("a JSON Patch document must be an array of operations")
    result = _deep(doc)
    for operation in patch:
        if not isinstance(operation, dict):
            raise PatchError("each patch operation must be an object")
        result = _apply_operation(result, operation)
    return result


def _apply_operation(doc, operation):
    """Apply one operation object to ``doc`` and return the (possibly new) root."""
    op = operation.get("op")
    if not isinstance(op, str) or op not in _OPERATIONS:
        raise PatchError("unknown or missing 'op': " + repr(op))
    if not isinstance(operation.get("path"), str):
        raise PatchError("each operation requires a string 'path'")
    tokens = _parse_pointer(operation["path"])

    value = None
    if op in _VALUE_OPS:
        if "value" not in operation:
            raise PatchError(repr(op) + " operation requires a 'value'")
        value = operation["value"]

    from_tokens = None
    if op in _FROM_OPS:
        if not isinstance(operation.get("from"), str):
            raise PatchError(repr(op) + " operation requires a string 'from'")
        from_tokens = _parse_pointer(operation["from"])

    if op == "add":
        if not tokens:  # 'add' at the root replaces the whole document.
            return _deep(value)
        parent, token = _resolve_parent(doc, tokens)
        _add(parent, token, value)
        return doc

    if op == "replace":
        if not tokens:
            return _deep(value)
        parent, token = _resolve_parent(doc, tokens)
        _replace(parent, token, value)
        return doc

    if op == "remove":
        if not tokens:
            raise PatchError("cannot remove the whole document")
        parent, token = _resolve_parent(doc, tokens)
        _remove(parent, token)
        return doc

    if op == "test":
        if not _json_equal(_resolve(doc, tokens), value):
            raise PatchError(
                "'test' operation failed: value at "
                + repr(operation["path"])
                + " differs"
            )
        return doc

    if op == "copy":
        copied = _resolve(doc, from_tokens)
        if not tokens:
            return _deep(copied)
        parent, token = _resolve_parent(doc, tokens)
        _add(parent, token, copied)
        return doc

    if op == "move":
        moved = _resolve(doc, from_tokens)
        if _is_descendant(doc, from_tokens, tokens):
            raise PatchError("cannot move a location into its own subtree")
        if from_tokens:
            parent, token = _resolve_parent(doc, from_tokens)
            _remove(parent, token)
        if not tokens:
            # Path is the root: 'add' there replaces the whole document.
            # Reachable only with from_tokens empty (root -> root, a no-op)
            # or with the moved subtree becoming the new document.
            return doc if not from_tokens else _deep(moved)
        parent, token = _resolve_parent(doc, tokens)
        _add(parent, token, moved)
        return doc

    raise AssertionError("unhandled operation: " + repr(op))
