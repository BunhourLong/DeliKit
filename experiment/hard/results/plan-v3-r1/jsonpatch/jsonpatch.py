"""RFC 6902 (JSON Patch) with RFC 6901 (JSON Pointer) paths.

Standard library only.  ``apply_patch`` never mutates its inputs and never
shares mutable data between the result and either input.
"""


class PatchError(ValueError):
    pass


_DIGITS = frozenset("0123456789")


def _deepcopy(value):
    """Deep-copy a JSON value with an explicit stack instead of recursion.

    ``copy.deepcopy`` recurses, so it hits ``RecursionError`` a few hundred
    levels deep; this walks dicts/lists with a work stack and copies every
    container it visits, so it supports nesting to any depth.  Scalars are
    shared (they are immutable JSON values).
    """
    if not isinstance(value, (dict, list)):
        return value
    memo = {id(value): {} if isinstance(value, dict) else []}
    stack = [value]
    while stack:
        src = stack.pop()
        dst = memo[id(src)]
        if isinstance(src, dict):
            for k, v in src.items():
                if isinstance(v, (dict, list)):
                    if id(v) not in memo:
                        memo[id(v)] = {} if isinstance(v, dict) else []
                        stack.append(v)
                    dst[k] = memo[id(v)]
                else:
                    dst[k] = v
        else:
            for v in src:
                if isinstance(v, (dict, list)):
                    if id(v) not in memo:
                        memo[id(v)] = {} if isinstance(v, dict) else []
                        stack.append(v)
                    dst.append(memo[id(v)])
                else:
                    dst.append(v)
    return memo[id(value)]


# ---------------------------------------------------------------------------
# RFC 6901 JSON Pointer
# ---------------------------------------------------------------------------

def _unescape_token(token):
    # Every '~' must be followed by '0' or '1'; anything else is a syntax
    # error even if a literal key with that spelling exists.
    i = 0
    while i < len(token):
        if token[i] == "~":
            if i + 1 >= len(token) or token[i + 1] not in "01":
                raise PatchError("invalid '~' escape in pointer token: %r" % (token,))
            i += 2
        else:
            i += 1
    # RFC 6901 / RFC 6902 A.14: '~1' -> '/' FIRST, then '~0' -> '~'.  Doing
    # '~0' first would turn '~01' into '~1' and then wrongly into '/'.
    return token.replace("~1", "/").replace("~0", "~")


def _parse_pointer(pointer):
    if not isinstance(pointer, str):
        raise PatchError("pointer must be a string")
    if pointer == "":
        return []  # the whole document
    if not pointer.startswith("/"):
        raise PatchError("non-empty pointer must start with '/': %r" % (pointer,))
    # Split on '/' BEFORE unescaping; no percent-decoding, no stripping.
    return [_unescape_token(tok) for tok in pointer.split("/")[1:]]


def _array_index(token):
    """RFC 6901 §4: base-ten ASCII digits, no sign, no leading zeros.

    '-' is NOT an index here; callers handle it specially where allowed.
    """
    if not token or any(c not in _DIGITS for c in token):
        raise PatchError("not a valid array index: %r" % (token,))
    if len(token) > 1 and token[0] == "0":
        raise PatchError("leading zero in array index: %r" % (token,))
    try:
        return int(token)
    except ValueError:
        # CPython >= 3.11 caps int() at ~4300 digits; such a token can never
        # be a valid index anyway, so report it as out of range.
        raise PatchError("array index out of range: %r" % (token,))


def _walk(root, tokens):
    """Resolve all tokens except the last; return the parent container."""
    cur = root
    for tok in tokens[:-1]:
        if isinstance(cur, dict):
            if tok not in cur:
                raise PatchError("no such member: %r" % (tok,))
            cur = cur[tok]
        elif isinstance(cur, list):
            idx = _array_index(tok)  # '-' cannot address an existing element
            if idx >= len(cur):
                raise PatchError("array index out of range: %r" % (tok,))
            cur = cur[idx]
        else:
            raise PatchError("cannot navigate through scalar at %r" % (tok,))
    return cur


def _get(root, tokens):
    """Value at ``tokens``; raises PatchError if it does not exist."""
    if not tokens:
        return root
    parent = _walk(root, tokens)
    last = tokens[-1]
    if isinstance(parent, dict):
        if last not in parent:
            raise PatchError("no such member: %r" % (last,))
        return parent[last]
    if isinstance(parent, list):
        idx = _array_index(last)
        if idx >= len(parent):
            raise PatchError("array index out of range: %r" % (last,))
        return parent[idx]
    raise PatchError("target parent is a scalar")


# ---------------------------------------------------------------------------
# RFC 6902 §4.1–§4.3 operation primitives (each returns the new root)
# ---------------------------------------------------------------------------

def _add(root, tokens, value):
    if not tokens:  # add at "" replaces the whole document
        return value
    parent = _walk(root, tokens)
    last = tokens[-1]
    if isinstance(parent, dict):
        parent[last] = value  # creates or replaces the member
    elif isinstance(parent, list):
        if last == "-":
            parent.append(value)
        else:
            idx = _array_index(last)
            if idx > len(parent):
                raise PatchError("array index out of range: %r" % (last,))
            # insert() at len() appends, so this covers idx == len(parent).
            parent.insert(idx, value)
    else:
        raise PatchError("add target parent is a scalar")
    return root


def _remove(root, tokens):
    if not tokens:
        raise PatchError("cannot remove the root document")
    parent = _walk(root, tokens)
    last = tokens[-1]
    if isinstance(parent, dict):
        if last not in parent:
            raise PatchError("no such member: %r" % (last,))
        del parent[last]
    elif isinstance(parent, list):
        idx = _array_index(last)  # '-' is an error here
        if idx >= len(parent):
            raise PatchError("array index out of range: %r" % (last,))
        del parent[idx]
    else:
        raise PatchError("remove target parent is a scalar")
    return root


def _replace(root, tokens, value):
    if not tokens:  # replace at "" replaces the whole document
        return value
    parent = _walk(root, tokens)
    last = tokens[-1]
    if isinstance(parent, dict):
        if last not in parent:
            raise PatchError("no such member: %r" % (last,))
        parent[last] = value
    elif isinstance(parent, list):
        idx = _array_index(last)  # '-' is an error here
        if idx >= len(parent):
            raise PatchError("array index out of range: %r" % (last,))
        parent[idx] = value
    else:
        raise PatchError("replace target parent is a scalar")
    return root


# ---------------------------------------------------------------------------
# RFC 6902 §4.6 JSON equality
# ---------------------------------------------------------------------------

def _json_equal(a, b):
    """RFC 6902 §4.6 equality, iteratively (explicit stack of (a, b) pairs).

    Booleans and null equal only themselves (True == 1 in Python is wrong
    for JSON semantics); int/float compare numerically; arrays are
    positional; objects compare as unordered member sets.
    """
    stack = [(a, b)]
    while stack:
        a, b = stack.pop()
        if isinstance(a, bool) or isinstance(b, bool):
            if not (isinstance(a, bool) and isinstance(b, bool) and a == b):
                return False
        elif a is None or b is None:
            if not (a is None and b is None):
                return False
        elif isinstance(a, str) and isinstance(b, str):
            if a != b:
                return False
        elif isinstance(a, (int, float)) and isinstance(b, (int, float)):
            if a != b:
                return False
        elif isinstance(a, list) and isinstance(b, list):
            if len(a) != len(b):
                return False
            stack.extend(zip(a, b))
        elif isinstance(a, dict) and isinstance(b, dict):
            if set(a) != set(b):
                return False
            stack.extend((v, b[k]) for k, v in a.items())
        else:
            return False
    return True


# ---------------------------------------------------------------------------
# RFC 6902 §4 operation dispatch
# ---------------------------------------------------------------------------

def _get_from(root, op):
    if "from" not in op:
        raise PatchError("operation requires 'from'")
    frm = op["from"]
    if not isinstance(frm, str):
        raise PatchError("'from' must be a string")
    return _parse_pointer(frm)


def _apply_op(root, op):
    if "op" not in op:
        raise PatchError("operation is missing 'op'")
    name = op["op"]
    if not isinstance(name, str):
        raise PatchError("'op' must be a string")
    if "path" not in op:
        raise PatchError("operation is missing 'path'")
    path = op["path"]
    if not isinstance(path, str):
        raise PatchError("'path' must be a string")
    tokens = _parse_pointer(path)

    if name == "add":
        if "value" not in op:
            raise PatchError("add requires 'value'")
        return _add(root, tokens, _deepcopy(op["value"]))

    if name == "remove":
        return _remove(root, tokens)

    if name == "replace":
        if "value" not in op:
            raise PatchError("replace requires 'value'")
        return _replace(root, tokens, _deepcopy(op["value"]))

    if name == "move":
        ftokens = _get_from(root, op)
        value = _deepcopy(_get(root, ftokens))  # 'from' must exist
        if ftokens == tokens:
            return root  # same location: allowed no-op
        if len(ftokens) < len(tokens) and tokens[:len(ftokens)] == ftokens:
            raise PatchError("'from' is a proper token prefix of 'path'")
        root = _remove(root, ftokens)
        return _add(root, tokens, value)  # destination evaluated after removal

    if name == "copy":
        ftokens = _get_from(root, op)
        # Deep-copy at insertion time so the copy can never alias (or form a
        # cycle with) the live document, even when copying into itself.
        return _add(root, tokens, _deepcopy(_get(root, ftokens)))

    if name == "test":
        if "value" not in op:
            raise PatchError("test requires 'value'")
        if not _json_equal(_get(root, tokens), op["value"]):
            raise PatchError("test failed")
        return root

    raise PatchError("unknown op: %r" % (name,))


def apply_patch(doc, patch):
    """Apply an RFC 6902 patch to ``doc`` and return the patched document.

    ``doc`` and ``patch`` are never modified; the result shares no mutable
    data with either.  Every error defined by RFC 6902/6901 raises
    :class:`PatchError`, leaving ``doc`` unchanged.
    """
    if not isinstance(patch, list):
        raise PatchError("patch must be a list of operations")
    root = _deepcopy(doc)  # atomicity + no shared mutable data
    for op in patch:
        if not isinstance(op, dict):
            raise PatchError("patch entry must be an object")
        root = _apply_op(root, op)
    return root
