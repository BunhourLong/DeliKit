"""RFC 6902 JSON Patch, with paths as RFC 6901 JSON Pointers."""

import copy


class PatchError(ValueError):
    """Raised for every case the RFCs define as an error."""


_OPERATIONS = ("add", "remove", "replace", "move", "copy", "test")


def _parse_pointer(path):
    """Parse an RFC 6901 JSON Pointer into a list of reference tokens.

    The empty string is the pointer to the whole document. "~1" unescapes to
    "/" and "~0" to "~"; any other "~" escape is an error.
    """
    if not isinstance(path, str):
        raise PatchError("JSON Pointer must be a string")
    if path == "":
        return []
    if not path.startswith("/"):
        raise PatchError("JSON Pointer must start with '/': " + repr(path))
    tokens = []
    for raw in path.split("/")[1:]:
        parts = []
        i = 0
        while i < len(raw):
            ch = raw[i]
            if ch == "~":
                if i + 1 >= len(raw) or raw[i + 1] not in "01":
                    raise PatchError(
                        "invalid '~' escape in JSON Pointer: " + repr(path)
                    )
                parts.append("/" if raw[i + 1] == "1" else "~")
                i += 2
            else:
                parts.append(ch)
                i += 1
        tokens.append("".join(parts))
    return tokens


def _array_index(token, allow_dash=False):
    """Translate a reference token into an array index.

    Indices must be canonical: no leading zeros except "0" itself. The token
    "-" is only valid where the caller allows it (array append in 'add').
    """
    if token == "-":
        if allow_dash:
            return "-"
        raise PatchError("'-' is only valid as an array index for 'add'")
    if not token or not (token.isascii() and token.isdigit()):
        raise PatchError("not a valid array index: " + repr(token))
    if len(token) > 1 and token[0] == "0":
        raise PatchError("array index has a leading zero: " + repr(token))
    return int(token)


def _walk(doc, tokens):
    """Resolve all but the last reference token; return (parent, last token)."""
    current = doc
    for token in tokens[:-1]:
        if isinstance(current, dict):
            if token not in current:
                raise PatchError("path does not exist: missing key " + repr(token))
            current = current[token]
        elif isinstance(current, list):
            index = _array_index(token)
            if index >= len(current):
                raise PatchError("path does not exist: index out of range")
            current = current[index]
        else:
            raise PatchError("path does not exist: cannot descend into a scalar")
    return current, tokens[-1]


def _get_value(doc, tokens):
    """Return the value at the location, or raise PatchError if it is absent."""
    if not tokens:
        return doc
    parent, token = _walk(doc, tokens)
    if isinstance(parent, dict):
        if token not in parent:
            raise PatchError("path does not exist: missing key " + repr(token))
        return parent[token]
    if isinstance(parent, list):
        index = _array_index(token)
        if index >= len(parent):
            raise PatchError("path does not exist: index out of range")
        return parent[index]
    raise PatchError("path does not exist: target is a scalar")


def _apply_add(parent, token, value):
    """Add value at the last location, whose parent is given."""
    value = copy.deepcopy(value)
    if isinstance(parent, dict):
        parent[token] = value
    elif isinstance(parent, list):
        if token == "-":
            parent.append(value)
        else:
            index = _array_index(token)
            if index > len(parent):
                raise PatchError("array index out of range for 'add'")
            parent.insert(index, value)
    else:
        raise PatchError("'add' target must be a member of an object or array")


def _insert(doc, tokens, value):
    """Add value at the location; return True if the whole document is replaced."""
    if not tokens:
        return True
    parent, token = _walk(doc, tokens)
    _apply_add(parent, token, value)
    return False


def _apply_remove(doc, tokens):
    """Remove the value at the location."""
    if not tokens:
        raise PatchError("cannot remove the whole document")
    parent, token = _walk(doc, tokens)
    if isinstance(parent, dict):
        if token not in parent:
            raise PatchError("path does not exist: missing key " + repr(token))
        del parent[token]
    elif isinstance(parent, list):
        index = _array_index(token)
        if index >= len(parent):
            raise PatchError("path does not exist: index out of range")
        del parent[index]
    else:
        raise PatchError("path does not exist: target is a scalar")


def _apply_replace(doc, tokens, value):
    """Replace the value at the location, which must already exist."""
    value = copy.deepcopy(value)
    if not tokens:
        return value
    parent, token = _walk(doc, tokens)
    if isinstance(parent, dict):
        if token not in parent:
            raise PatchError("path does not exist: missing key " + repr(token))
        parent[token] = value
    elif isinstance(parent, list):
        index = _array_index(token)
        if index >= len(parent):
            raise PatchError("path does not exist: index out of range")
        parent[index] = value
    else:
        raise PatchError("path does not exist: target is a scalar")
    return None


def _json_equal(a, b):
    """Deep equality on parsed JSON, keeping bools distinct from numbers."""
    if isinstance(a, bool) or isinstance(b, bool):
        return isinstance(a, bool) and isinstance(b, bool) and a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return a == b
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(
            _json_equal(a[k], b[k]) for k in a
        )
    if isinstance(a, list):
        return len(a) == len(b) and all(
            _json_equal(x, y) for x, y in zip(a, b)
        )
    return a == b


def apply_patch(doc, patch):
    """Apply an RFC 6902 patch to doc and return the patched document.

    Neither doc nor patch is modified, and the result shares no mutable data
    with either. Raises PatchError on any case the RFCs define as an error;
    doc is left unchanged after an error.
    """
    if not isinstance(patch, list):
        raise PatchError("patch must be a list of operations")
    result = copy.deepcopy(doc)
    for operation in patch:
        if not isinstance(operation, dict):
            raise PatchError("each patch operation must be an object")
        name = operation.get("op")
        if not isinstance(name, str) or name not in _OPERATIONS:
            raise PatchError("unknown operation: " + repr(name))
        if "path" not in operation:
            raise PatchError("operation is missing 'path'")
        tokens = _parse_pointer(operation["path"])
        if name in ("add", "replace", "test") and "value" not in operation:
            raise PatchError("operation is missing 'value'")
        source = None
        if name in ("move", "copy"):
            if "from" not in operation:
                raise PatchError("operation is missing 'from'")
            source = _parse_pointer(operation["from"])

        if name == "add":
            if _insert(result, tokens, operation["value"]):
                result = copy.deepcopy(operation["value"])
        elif name == "remove":
            _apply_remove(result, tokens)
        elif name == "replace":
            replacement = _apply_replace(result, tokens, operation["value"])
            if replacement is not None or not tokens:
                result = replacement
        elif name == "move":
            if source != tokens and tokens[: len(source)] == source:
                raise PatchError("'from' must not be a proper prefix of 'path'")
            value = _get_value(result, source)
            _apply_remove(result, source)
            if _insert(result, tokens, value):
                result = value
        elif name == "copy":
            value = _get_value(result, source)
            if _insert(result, tokens, value):
                result = copy.deepcopy(value)
        else:  # test
            actual = _get_value(result, tokens)
            if not _json_equal(actual, operation["value"]):
                raise PatchError("'test' operation failed")
    return result
