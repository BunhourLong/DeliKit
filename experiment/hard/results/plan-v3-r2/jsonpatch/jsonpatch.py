"""RFC 6902 JSON Patch with RFC 6901 JSON Pointer paths.

Stdlib only. apply_patch(doc, patch) never mutates doc or patch and raises
PatchError (a ValueError) for every case the RFCs define as an error.
"""

import copy
import re


class PatchError(ValueError):
    pass


# Array index token: ASCII digits, no leading zeros, or "-" (append marker).
_INDEX_RE = re.compile(r"0|[1-9][0-9]*")

_OPS = ("add", "remove", "replace", "move", "copy", "test")


def _parse_pointer(pointer):
    """Decode a JSON Pointer (RFC 6901) into a list of unescaped tokens.

    "" -> [] (the whole document). Anything not "" and not starting with "/"
    is an error. Tokens are unescaped in one left-to-right pass so "~01"
    decodes to "~1" and "~1" to "/" without two-pass-replace mistakes.
    """
    if not isinstance(pointer, str):
        raise PatchError("path must be a string")
    if pointer == "":
        return []
    if not pointer.startswith("/"):
        raise PatchError("pointer must be empty or start with '/': %r" % (pointer,))
    tokens = []
    for raw in pointer[1:].split("/"):
        out = []
        i = 0
        while i < len(raw):
            ch = raw[i]
            if ch == "~":
                if i + 1 >= len(raw) or raw[i + 1] not in ("0", "1"):
                    raise PatchError("invalid escape in pointer: %r" % (raw,))
                out.append("~" if raw[i + 1] == "0" else "/")
                i += 2
            else:
                out.append(ch)
                i += 1
        tokens.append("".join(out))
    return tokens


def _list_index(token, length, allow_append):
    """Resolve a list index token against a list of the given length.

    allow_append=True accepts "-" and index == length (add semantics);
    otherwise "-" and index == length are errors (remove/replace/test).
    """
    if token == "-":
        if allow_append:
            return length
        raise PatchError('index "-" is only valid for add')
    if not _INDEX_RE.fullmatch(token):
        raise PatchError("invalid array index token: %r" % (token,))
    try:
        index = int(token)
    except ValueError:  # CPython >= 3.11 caps int(str) at 4300 digits
        raise PatchError("array index token too long: %r" % (token,)) from None
    if index > length or (index == length and not allow_append):
        raise PatchError("array index out of range: %r" % (token,))
    return index


def _walk(root, tokens):
    """Return (parent, last_token): the container holding the final token.

    Traversal through a scalar, a missing dict key, or an out-of-range list
    index raises PatchError. tokens == [] means the root (returns (None, None)).
    """
    if not tokens:
        return None, None
    parent = root
    for token in tokens[:-1]:
        if isinstance(parent, dict):
            if token not in parent:
                raise PatchError("no such key: %r" % (token,))
            parent = parent[token]
        elif isinstance(parent, list):
            parent = parent[_list_index(token, len(parent), allow_append=False)]
        else:
            raise PatchError("cannot traverse through scalar at %r" % (token,))
    return parent, tokens[-1]


def _get(root, tokens):
    """Return the value at the pointer location (existence required)."""
    if not tokens:
        return root
    parent, token = _walk(root, tokens)
    if isinstance(parent, dict):
        if token not in parent:
            raise PatchError("no such key: %r" % (token,))
        return parent[token]
    if isinstance(parent, list):
        return parent[_list_index(token, len(parent), allow_append=False)]
    raise PatchError("target parent is a scalar")


def _add_at(root, tokens, value):
    """add semantics: dict insert/replace, list insert with 0..len bounds."""
    if not tokens:  # add at root replaces the whole document
        return value
    parent, token = _walk(root, tokens)
    if isinstance(parent, dict):
        parent[token] = value
    elif isinstance(parent, list):
        index = _list_index(token, len(parent), allow_append=True)
        parent.insert(index, value)
    else:
        raise PatchError("add target parent is a scalar")
    return root


def _remove_at(root, tokens):
    """remove semantics: target must exist; remove "" is an error."""
    if not tokens:
        raise PatchError("cannot remove the root document")
    parent, token = _walk(root, tokens)
    if isinstance(parent, dict):
        if token not in parent:
            raise PatchError("no such key: %r" % (token,))
        del parent[token]
    elif isinstance(parent, list):
        del parent[_list_index(token, len(parent), allow_append=False)]
    else:
        raise PatchError("remove target parent is a scalar")


def _replace_at(root, tokens, value):
    """replace semantics: target must exist (index < len, no "-")."""
    if not tokens:  # replace at root replaces the whole document
        return value
    parent, token = _walk(root, tokens)
    if isinstance(parent, dict):
        if token not in parent:
            raise PatchError("no such key: %r" % (token,))
        parent[token] = value
    elif isinstance(parent, list):
        index = _list_index(token, len(parent), allow_append=False)
        parent[index] = value
    else:
        raise PatchError("replace target parent is a scalar")
    return root


def _json_equal(a, b):
    """JSON equality: bools are not numbers; int and float numbers compare
    by value; dict order irrelevant; array order and length matter."""
    if a is None or b is None:
        return a is b
    if isinstance(a, bool) or isinstance(b, bool):
        return isinstance(a, bool) and isinstance(b, bool) and a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return a == b
    if isinstance(a, dict):
        if not isinstance(b, dict) or set(a) != set(b):
            return False
        return all(_json_equal(a[key], b[key]) for key in a)
    if isinstance(a, list):
        if not isinstance(b, list) or len(a) != len(b):
            return False
        return all(_json_equal(x, y) for x, y in zip(a, b))
    if isinstance(a, str):
        return isinstance(b, str) and a == b
    # Non-JSON values (defensive): require the same type.
    return type(a) is type(b) and a == b


def _validate_operation(op):
    """Structurally validate one operation; returns (op_name, tokens, from_tokens)."""
    if not isinstance(op, dict):
        raise PatchError("patch element is not an object")
    name = op.get("op")
    if not isinstance(name, str):
        raise PatchError("missing or non-string 'op'")
    if name not in _OPS:
        raise PatchError("unknown op: %r" % (name,))
    path = op.get("path")
    if not isinstance(path, str):
        raise PatchError("missing or non-string 'path'")
    tokens = _parse_pointer(path)
    from_tokens = None
    if name in ("add", "replace", "test"):
        if "value" not in op:
            raise PatchError("%s requires a 'value' member" % (name,))
    elif name in ("move", "copy"):
        source = op.get("from")
        if not isinstance(source, str):
            raise PatchError("%s requires a string 'from'" % (name,))
        from_tokens = _parse_pointer(source)
    return name, tokens, from_tokens


def apply_patch(doc, patch):
    """Apply an RFC 6902 patch to a JSON document, returning the result.

    doc and patch are never modified; the returned value shares no mutable
    object with either. Raises PatchError on any malformed patch or pointer,
    leaving doc untouched.
    """
    if not isinstance(patch, list):
        raise PatchError("patch must be a list of operations")
    result = copy.deepcopy(doc)
    for op in patch:
        name, tokens, from_tokens = _validate_operation(op)
        if name == "add":
            result = _add_at(result, tokens, copy.deepcopy(op["value"]))
        elif name == "remove":
            _remove_at(result, tokens)
        elif name == "replace":
            result = _replace_at(result, tokens, copy.deepcopy(op["value"]))
        elif name == "move":
            # All checks and lookups happen before any mutation.
            if (
                len(from_tokens) < len(tokens)
                and tokens[: len(from_tokens)] == from_tokens
            ):
                raise PatchError("'from' must not be a proper prefix of 'path'")
            value = _get(result, from_tokens)
            if tokens != from_tokens:  # same location -> no-op
                _remove_at(result, from_tokens)
                result = _add_at(result, tokens, value)
        elif name == "copy":
            result = _add_at(result, tokens, copy.deepcopy(_get(result, from_tokens)))
        else:  # test
            if not _json_equal(_get(result, tokens), op["value"]):
                raise PatchError("test failed")
    return result
