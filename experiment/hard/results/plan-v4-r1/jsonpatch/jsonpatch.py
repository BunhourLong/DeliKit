"""RFC 6902 JSON Patch with RFC 6901 JSON Pointer paths.

Standard library only.

`apply_patch(doc, patch)` never mutates `doc` or `patch`: it deep-copies
`doc` up front and applies every operation only to that copy, so an error
partway through the patch leaves the original document untouched, and the
returned document shares no mutable data with `patch` (values taken from
the patch are deep-copied before insertion).
"""

import copy


class PatchError(ValueError):
    """Raised for every error RFC 6901 or RFC 6902 defines."""


_DIGITS = "0123456789"


def _deepcopy(value):
    """copy.deepcopy, with pathologically deep JSON raising PatchError
    instead of an uncaught RecursionError."""
    try:
        return copy.deepcopy(value)
    except RecursionError:
        raise PatchError("value too deeply nested to copy")


# ---------------------------------------------------------------------------
# RFC 6901 JSON Pointer
# ---------------------------------------------------------------------------

def _unescape(token):
    """Decode one reference token (RFC 6901 section 4)."""
    if "~" not in token:
        return token
    out = []
    i = 0
    while i < len(token):
        ch = token[i]
        if ch == "~":
            if i + 1 >= len(token) or token[i + 1] not in "01":
                raise PatchError("invalid pointer escape in %r" % (token,))
            out.append("/" if token[i + 1] == "1" else "~")
            i += 2
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def _parse_pointer(pointer):
    """Parse an RFC 6901 pointer into a list of decoded reference tokens."""
    if pointer == "":
        return []
    if not isinstance(pointer, str) or not pointer.startswith("/"):
        raise PatchError("invalid JSON pointer: %r" % (pointer,))
    return [_unescape(token) for token in pointer.split("/")[1:]]


def _pointer_tokens(pointer, op, field):
    """Validate that an operation field is a string pointer and parse it."""
    if not isinstance(pointer, str):
        raise PatchError("%s: %s must be a string" % (op, field))
    return _parse_pointer(pointer)


def _parse_index(token):
    """Decode an array index token; None means the '-' append position."""
    if token == "-":
        return None
    if not token or any(ch not in _DIGITS for ch in token):
        raise PatchError("invalid array index: %r" % (token,))
    if len(token) > 1 and token[0] == "0":
        raise PatchError("array index with leading zero: %r" % (token,))
    try:
        return int(token)
    except ValueError:
        # CPython >= 3.11 caps int() string conversion at ~4300 digits.
        raise PatchError("array index too long: %r" % (token,))


# ---------------------------------------------------------------------------
# Navigation helpers
# ---------------------------------------------------------------------------

def _step(node, token):
    """Descend one level from `node` through an existing `token`."""
    if isinstance(node, dict):
        if token not in node:
            raise PatchError("pointer not found: %r" % (token,))
        return node[token]
    if isinstance(node, list):
        index = _parse_index(token)
        if index is None or index >= len(node):
            raise PatchError("array index out of bounds: %r" % (token,))
        return node[index]
    raise PatchError("pointer descends through a scalar: %r" % (token,))


def _walk(doc, tokens):
    """Walk all but the last token; return (parent, last_token).

    `tokens` must be non-empty (the whole document is handled per-op).
    """
    node = doc
    for token in tokens[:-1]:
        node = _step(node, token)
    return node, tokens[-1]


def _require_parent(parent, token, op):
    """Validate that parent/token names a writable location."""
    if isinstance(parent, dict):
        return
    if isinstance(parent, list):
        _parse_index(token)  # validates index syntax, allows '-'
        return
    raise PatchError("%s: pointer into a scalar: %r" % (op, token))


def _existing_value(parent, token):
    """Return the value at an existing parent/token location."""
    if isinstance(parent, dict):
        if token not in parent:
            raise PatchError("pointer not found: %r" % (token,))
        return parent[token]
    if isinstance(parent, list):
        index = _parse_index(token)
        if index is None or index >= len(parent):
            raise PatchError("array index out of bounds: %r" % (token,))
        return parent[index]
    raise PatchError("pointer into a scalar: %r" % (token,))


# ---------------------------------------------------------------------------
# Mutators (operate on the deep-copied result only)
# ---------------------------------------------------------------------------

def _add_value(parent, token, value):
    """RFC 6902 section 4.1 'add'."""
    if isinstance(parent, dict):
        parent[token] = value  # replaces the value of an existing member
        return
    index = _parse_index(token)
    if index is None:  # '-' appends
        index = len(parent)
    elif index > len(parent):
        raise PatchError("array index out of bounds: %r" % (token,))
    parent.insert(index, value)  # index == len appends


def _remove_value(parent, token):
    """RFC 6902 section 4.2 'remove'."""
    if isinstance(parent, dict):
        if token not in parent:
            raise PatchError("pointer not found: %r" % (token,))
        del parent[token]
        return
    index = _parse_index(token)
    if index is None or index >= len(parent):
        raise PatchError("array index out of bounds: %r" % (token,))
    del parent[index]


def _replace_value(parent, token, value):
    """RFC 6902 section 4.3 'replace'."""
    if isinstance(parent, dict):
        if token not in parent:
            raise PatchError("pointer not found: %r" % (token,))
        parent[token] = value
        return
    index = _parse_index(token)
    if index is None or index >= len(parent):
        raise PatchError("array index out of bounds: %r" % (token,))
    parent[index] = value


# ---------------------------------------------------------------------------
# Equality (RFC 6902 section 4.6 'test')
# ---------------------------------------------------------------------------

def _json_equal(a, b):
    """JSON equality (see _json_equal_impl); deep nesting raises PatchError."""
    try:
        return _json_equal_impl(a, b)
    except RecursionError:
        raise PatchError("values too deeply nested to compare")


def _json_equal_impl(a, b):
    """JSON equality.

    Policy: compared by value, structurally. Numbers compare across int and
    float (JSON has a single number type, so 1 == 1.0). Booleans are a
    distinct JSON type from numbers, so True != 1 despite Python's int
    subclassing.
    """
    if isinstance(a, bool) != isinstance(b, bool):
        return False
    if isinstance(a, dict):
        if not isinstance(b, dict) or set(a) != set(b):
            return False
        return all(_json_equal(a[key], b[key]) for key in a)
    if isinstance(a, list):
        if not isinstance(b, list) or len(a) != len(b):
            return False
        return all(_json_equal(x, y) for x, y in zip(a, b))
    if isinstance(b, (dict, list)):
        return False
    return a == b


# ---------------------------------------------------------------------------
# Operations
# ---------------------------------------------------------------------------

def _apply_op(doc, op_obj):
    """Apply one operation to `doc`; return the (possibly new) document.

    Operations targeting the root ('') may replace the whole document, so
    the return value must be used as the current document.
    """
    if not isinstance(op_obj, dict):
        raise PatchError("each operation must be an object")
    op = op_obj.get("op")
    if not isinstance(op, str):
        raise PatchError("missing or invalid 'op' field")
    if "path" not in op_obj:
        raise PatchError("%s: missing 'path'" % (op,))
    tokens = _pointer_tokens(op_obj["path"], op, "path")

    if op == "add":
        if "value" not in op_obj:
            raise PatchError("add: missing 'value'")
        value = _deepcopy(op_obj["value"])
        if not tokens:
            return value  # RFC 6902 A.14: the document itself is replaced
        parent, token = _walk(doc, tokens)
        _require_parent(parent, token, "add")
        _add_value(parent, token, value)

    elif op == "remove":
        if not tokens:
            raise PatchError("remove: the root document cannot be removed")
        parent, token = _walk(doc, tokens)
        _require_parent(parent, token, "remove")
        _remove_value(parent, token)

    elif op == "replace":
        if "value" not in op_obj:
            raise PatchError("replace: missing 'value'")
        value = _deepcopy(op_obj["value"])
        if not tokens:
            return value  # replace is remove+add; at the root, add replaces
        parent, token = _walk(doc, tokens)
        _require_parent(parent, token, "replace")
        _replace_value(parent, token, value)

    elif op in ("move", "copy"):
        if "from" not in op_obj:
            raise PatchError("%s: missing 'from'" % (op,))
        src_tokens = _pointer_tokens(op_obj["from"], op, "from")
        if op == "move":
            if src_tokens == tokens:
                # Same location (including the whole document at ''):
                # the value must exist; otherwise a no-op.
                if not tokens:
                    return doc
                parent, token = _walk(doc, tokens)
                _require_parent(parent, token, "move")
                _existing_value(parent, token)
                return doc
            if not src_tokens:
                raise PatchError("move: 'from' cannot be the whole document")
            if len(src_tokens) < len(tokens) and tokens[:len(src_tokens)] == src_tokens:
                raise PatchError(
                    "move: 'from' must not be a proper ancestor of 'path'")
        if not tokens:
            # Destination is the root: the document is replaced by the
            # source value, mirroring add at the root (RFC 6902 A.14).
            if not src_tokens:
                return _deepcopy(doc)  # copy the whole document to the root
            src_parent, src_token = _walk(doc, src_tokens)
            _require_parent(src_parent, src_token, op)
            value = _existing_value(src_parent, src_token)
            if op == "copy":
                value = _deepcopy(value)
            else:
                _remove_value(src_parent, src_token)
            return value
        if op == "move":
            # RFC 6902 4.4: move is remove-then-add, so the add's path must
            # be resolved against the post-removal document.
            src_parent, src_token = _walk(doc, src_tokens)
            _require_parent(src_parent, src_token, "move")
            value = _existing_value(src_parent, src_token)
            _remove_value(src_parent, src_token)
            dst_parent, dst_token = _walk(doc, tokens)
            _require_parent(dst_parent, dst_token, "move")
            _add_value(dst_parent, dst_token, value)
        else:
            # copy mutates nothing until the add, so either order works.
            dst_parent, dst_token = _walk(doc, tokens)
            _require_parent(dst_parent, dst_token, "copy")
            if not src_tokens:
                value = _deepcopy(doc)  # copy the whole document
            else:
                src_parent, src_token = _walk(doc, src_tokens)
                _require_parent(src_parent, src_token, "copy")
                value = _deepcopy(_existing_value(src_parent, src_token))
            _add_value(dst_parent, dst_token, value)

    elif op == "test":
        if "value" not in op_obj:
            raise PatchError("test: missing 'value'")
        if not tokens:
            if not _json_equal(doc, op_obj["value"]):
                raise PatchError("test failed")
            return doc
        parent, token = _walk(doc, tokens)
        _require_parent(parent, token, "test")
        if not _json_equal(_existing_value(parent, token), op_obj["value"]):
            raise PatchError("test failed")

    else:
        raise PatchError("unknown op: %r" % (op,))
    return doc


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def apply_patch(doc, patch):
    """Apply an RFC 6902 patch to `doc` and return the patched document.

    Neither `doc` nor `patch` is modified. The result shares no mutable
    data with `patch`. Raises PatchError for every error the RFCs define,
    leaving `doc` unchanged.
    """
    if not isinstance(patch, list):
        raise PatchError("patch must be a list")
    result = _deepcopy(doc)
    for op_obj in patch:
        result = _apply_op(result, op_obj)
    return result
