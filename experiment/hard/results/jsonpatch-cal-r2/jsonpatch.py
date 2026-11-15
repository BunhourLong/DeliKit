"""RFC 6902 (JSON Patch) over RFC 6901 (JSON Pointer).

`apply_patch(doc, patch)` applies a JSON Patch document to a parsed JSON
document and returns the patched result. The inputs are never modified and
the result shares no mutable data with `patch`. Every error the RFCs define
raises `PatchError`.
"""

import copy

__all__ = ["PatchError", "apply_patch"]


class PatchError(ValueError):
    """Raised for every error RFC 6902 or RFC 6901 defines."""


_VALID_OPS = frozenset(("add", "remove", "replace", "move", "copy", "test"))
_DIGITS = frozenset("0123456789")
_APPEND = -1  # sentinel index for the "-" array token


def _decode_token(token):
    """Decode one RFC 6901 reference token (~1 -> '/', ~0 -> '~')."""
    if "~" not in token:
        return token
    out = []
    i = 0
    while i < len(token):
        ch = token[i]
        if ch == "~":
            if i + 1 >= len(token) or token[i + 1] not in "01":
                raise PatchError(
                    "invalid '~' escape in JSON pointer token: %r" % (token,)
                )
            out.append("/" if token[i + 1] == "1" else "~")
            i += 2
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def _parse_pointer(pointer):
    """Return the decoded reference tokens of an RFC 6901 pointer."""
    if not isinstance(pointer, str):
        raise PatchError("JSON pointer must be a string, got %r" % (pointer,))
    if pointer == "":
        return []
    if not pointer.startswith("/"):
        raise PatchError("JSON pointer must start with '/': %r" % (pointer,))
    return [_decode_token(token) for token in pointer.split("/")[1:]]


def _array_index(token, allow_dash):
    """Translate an array reference token into an index (RFC 6901 rules).

    ASCII digits only, no leading zeros ("0" itself is fine). With
    `allow_dash`, "-" is the append position of an add operation.
    """
    if token == "-":
        if allow_dash:
            return _APPEND
        raise PatchError("array token '-' addresses no existing element")
    if not token or not all(ch in _DIGITS for ch in token):
        raise PatchError("invalid array index token: %r" % (token,))
    if len(token) > 1 and token[0] == "0":
        raise PatchError("array index with leading zero: %r" % (token,))
    return int(token)


def _resolve_parent(doc, tokens):
    """Walk all tokens but the last; return the container holding the last."""
    current = doc
    for token in tokens[:-1]:
        if isinstance(current, dict):
            if token not in current:
                raise PatchError("no such member: %r" % (token,))
            current = current[token]
        elif isinstance(current, list):
            index = _array_index(token, allow_dash=False)
            if index >= len(current):
                raise PatchError("array index out of range: %r" % (token,))
            current = current[index]
        else:
            raise PatchError(
                "cannot descend into %r via token %r" % (current, token)
            )
    return current


def _resolve_value(doc, tokens):
    """Return the value a pointer addresses; the whole document for []."""
    if not tokens:
        return doc
    parent = _resolve_parent(doc, tokens)
    token = tokens[-1]
    if isinstance(parent, dict):
        if token not in parent:
            raise PatchError("no such member: %r" % (token,))
        return parent[token]
    if isinstance(parent, list):
        index = _array_index(token, allow_dash=False)
        if index >= len(parent):
            raise PatchError("array index out of range: %r" % (token,))
        return parent[index]
    raise PatchError("cannot address a member of a scalar value")


def _op_add(doc, tokens, value):
    value = copy.deepcopy(value)
    if not tokens:
        return value
    parent = _resolve_parent(doc, tokens)
    token = tokens[-1]
    if isinstance(parent, dict):
        parent[token] = value
        return doc
    if isinstance(parent, list):
        index = _array_index(token, allow_dash=True)
        if index == _APPEND:
            parent.append(value)
        elif index <= len(parent):
            parent.insert(index, value)
        else:
            raise PatchError("array index out of range: %r" % (token,))
        return doc
    raise PatchError("cannot add a member to a scalar value")


def _op_replace(doc, tokens, value):
    value = copy.deepcopy(value)
    if not tokens:
        return value
    parent = _resolve_parent(doc, tokens)
    token = tokens[-1]
    if isinstance(parent, dict):
        if token not in parent:
            raise PatchError("replace target does not exist: %r" % (token,))
        parent[token] = value
        return doc
    if isinstance(parent, list):
        index = _array_index(token, allow_dash=False)
        if index >= len(parent):
            raise PatchError("replace target does not exist: %r" % (token,))
        parent[index] = value
        return doc
    raise PatchError("cannot replace a member of a scalar value")


def _op_remove(doc, tokens):
    if not tokens:
        raise PatchError("cannot remove the whole document")
    parent = _resolve_parent(doc, tokens)
    token = tokens[-1]
    if isinstance(parent, dict):
        if token not in parent:
            raise PatchError("remove target does not exist: %r" % (token,))
        del parent[token]
        return doc
    if isinstance(parent, list):
        index = _array_index(token, allow_dash=False)
        if index >= len(parent):
            raise PatchError("remove target does not exist: %r" % (token,))
        del parent[index]
        return doc
    raise PatchError("cannot remove a member of a scalar value")


def _op_move(doc, from_tokens, tokens):
    if not from_tokens:
        raise PatchError("cannot move the whole document")
    value = copy.deepcopy(_resolve_value(doc, from_tokens))
    doc = _op_remove(doc, from_tokens)
    return _op_add(doc, tokens, value)


def _op_copy(doc, from_tokens, tokens):
    value = copy.deepcopy(_resolve_value(doc, from_tokens))
    return _op_add(doc, tokens, value)


def _json_equal(a, b):
    """JSON equality: booleans are distinct from numbers, 1 == 1.0."""
    if isinstance(a, bool) or isinstance(b, bool):
        return isinstance(a, bool) and isinstance(b, bool) and a == b
    if isinstance(a, dict):
        return (
            isinstance(b, dict)
            and a.keys() == b.keys()
            and all(_json_equal(a[key], b[key]) for key in a)
        )
    if isinstance(a, list):
        return (
            isinstance(b, list)
            and len(a) == len(b)
            and all(_json_equal(x, y) for x, y in zip(a, b))
        )
    if isinstance(a, (int, float)):
        return isinstance(b, (int, float)) and a == b
    if isinstance(a, str):
        return isinstance(b, str) and a == b
    return a == b  # None vs None, and a safety net for exotic values


def _op_test(doc, tokens, value):
    if not _json_equal(_resolve_value(doc, tokens), value):
        raise PatchError("test operation failed at %r" % ("/".join(tokens),))


def apply_patch(doc, patch):
    """Apply an RFC 6902 patch to `doc` and return the patched document.

    Raises PatchError for any error the RFC defines; `doc` and `patch` are
    never modified and the result shares no mutable data with `patch`.
    """
    if not isinstance(patch, list):
        raise PatchError("patch must be a list of operations")
    result = copy.deepcopy(doc)
    for op in patch:
        if not isinstance(op, dict):
            raise PatchError("each patch operation must be an object")
        name = op.get("op")
        if not isinstance(name, str) or name not in _VALID_OPS:
            raise PatchError("unknown operation: %r" % (name,))
        if name in ("add", "replace", "test"):
            if "value" not in op:
                raise PatchError("%r requires a 'value' member" % (name,))
            value = op["value"]
        else:
            value = None
        if name in ("move", "copy"):
            if "from" not in op:
                raise PatchError("%r requires a 'from' member" % (name,))
            from_tokens = _parse_pointer(op["from"])
        else:
            from_tokens = None
        tokens = _parse_pointer(op.get("path"))
        if name == "add":
            result = _op_add(result, tokens, value)
        elif name == "replace":
            result = _op_replace(result, tokens, value)
        elif name == "remove":
            result = _op_remove(result, tokens)
        elif name == "move":
            result = _op_move(result, from_tokens, tokens)
        elif name == "copy":
            result = _op_copy(result, from_tokens, tokens)
        else:  # test
            _op_test(result, tokens, value)
    return result
