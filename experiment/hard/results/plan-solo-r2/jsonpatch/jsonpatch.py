"""JSON Patch (RFC 6902) with RFC 6901 JSON Pointer paths.

`apply_patch(doc, patch)` returns the patched document.  It never modifies
`doc` or `patch`, the returned document shares no mutable data with
`patch`, and every case the RFCs define as an error raises `PatchError`
(a ValueError subclass).  Because the whole work happens on a deep copy,
`doc` is unchanged after an error.
"""

import copy


class PatchError(ValueError):
    pass


_OPERATIONS = ("add", "remove", "replace", "move", "copy", "test")


def apply_patch(doc, patch):
    """Apply a JSON Patch document; returns the patched document."""
    if not isinstance(patch, list):
        raise PatchError("patch must be a list of operation objects")
    result = copy.deepcopy(doc)
    for operation in patch:
        if not isinstance(operation, dict):
            raise PatchError("each patch operation must be an object")
        kind = operation.get("op")
        if not isinstance(kind, str) or kind not in _OPERATIONS:
            raise PatchError("unrecognized op: %r" % (kind,))
        path = operation.get("path")
        if not isinstance(path, str):
            raise PatchError("'path' must be a string")
        tokens = _parse_pointer(path)
        if kind in ("add", "replace"):
            if "value" not in operation:
                raise PatchError("missing 'value' parameter")
            value = copy.deepcopy(operation["value"])
            if kind == "add":
                result = _add(result, tokens, value)
            else:
                result = _replace(result, tokens, value)
        elif kind == "remove":
            result = _remove(result, tokens)
        elif kind == "test":
            if "value" not in operation:
                raise PatchError("missing 'value' parameter")
            _test(result, tokens, operation["value"])
        else:  # move and copy both need 'from'
            source = operation.get("from")
            if not isinstance(source, str):
                raise PatchError("'from' must be a string")
            source_tokens = _parse_pointer(source)
            value = _walk(result, source_tokens)
            if kind == "copy":
                result = _add(result, tokens, copy.deepcopy(value))
            else:
                if not source_tokens:
                    raise PatchError("cannot move the whole document")
                _remove(result, source_tokens)
                result = _add(result, tokens, value)
    return result


def _parse_pointer(pointer):
    """Split an RFC 6901 JSON Pointer into unescaped reference tokens."""
    if pointer == "":
        return []
    if not pointer.startswith("/"):
        raise PatchError("JSON Pointer must start with a slash")
    tokens = []
    for raw in pointer.split("/")[1:]:
        _check_escapes(raw)
        tokens.append(raw.replace("~1", "/").replace("~0", "~"))
    return tokens


def _check_escapes(token):
    """Every '~' must introduce the escape '~0' or '~1'."""
    index = token.find("~")
    while index != -1:
        if index + 1 >= len(token) or token[index + 1] not in "01":
            raise PatchError("invalid JSON Pointer escape: %r" % token)
        index = token.find("~", index + 2)


def _walk(document, tokens):
    """Resolve a pointer prefix to the value it references."""
    value = document
    for token in tokens:
        value = _step(value, token)
    return value


def _step(value, token):
    if isinstance(value, dict):
        if token not in value:
            raise PatchError("path does not exist: %r" % token)
        return value[token]
    if isinstance(value, list):
        index = _array_index(token)
        if index is None or index >= len(value):
            raise PatchError("path does not exist: %r" % token)
        return value[index]
    raise PatchError("path does not exist: %r" % token)


def _add(document, tokens, value):
    """add: create or overwrite a member, or insert/append in an array."""
    if not tokens:
        return value  # adding at the root replaces the whole document
    container = _walk(document, tokens[:-1])
    token = tokens[-1]
    if isinstance(container, dict):
        container[token] = value
    elif isinstance(container, list):
        if token == "-":
            container.append(value)
        else:
            index = _array_index(token)
            if index is None or index > len(container):
                raise PatchError("array index out of bounds: %r" % token)
            container.insert(index, value)
    else:
        raise PatchError("cannot add to a scalar value")
    return document


def _replace(document, tokens, value):
    if not tokens:
        return value  # replacing the root replaces the whole document
    container = _walk(document, tokens[:-1])
    token = tokens[-1]
    if isinstance(container, dict):
        if token not in container:
            raise PatchError("replace target does not exist: %r" % token)
        container[token] = value
    elif isinstance(container, list):
        index = _array_index(token)
        if index is None or index >= len(container):
            raise PatchError("replace target does not exist: %r" % token)
        container[index] = value
    else:
        raise PatchError("replace target does not exist: %r" % token)
    return document


def _remove(document, tokens):
    if not tokens:
        raise PatchError("cannot remove the whole document")
    container = _walk(document, tokens[:-1])
    token = tokens[-1]
    if isinstance(container, dict):
        if token not in container:
            raise PatchError("remove target does not exist: %r" % token)
        del container[token]
    elif isinstance(container, list):
        index = _array_index(token)
        if index is None or index >= len(container):
            raise PatchError("remove target does not exist: %r" % token)
        del container[index]
    else:
        raise PatchError("remove target does not exist: %r" % token)
    return document


def _test(document, tokens, value):
    actual = _walk(document, tokens)
    if not _json_equal(actual, value):
        raise PatchError("test operation failed")


def _json_equal(a, b):
    """Deep equality with JSON semantics: true != 1, null is not false."""
    if isinstance(a, bool) or isinstance(b, bool):
        return isinstance(a, bool) and isinstance(b, bool) and a == b
    if isinstance(a, dict):
        return (isinstance(b, dict) and a.keys() == b.keys()
                and all(_json_equal(a[k], b[k]) for k in a))
    if isinstance(a, list):
        return (isinstance(b, list) and len(a) == len(b)
                and all(_json_equal(x, y) for x, y in zip(a, b)))
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return a == b  # JSON numbers: 1 == 1.0
    return type(a) is type(b) and a == b


def _array_index(token):
    """An RFC 6901 array index: '0' or digits without a leading zero.

    Returns None for '-' and for anything that is not an index.
    """
    if not (token.isascii() and token.isdigit()):
        return None
    if len(token) > 1 and token[0] == "0":
        return None
    return int(token)
