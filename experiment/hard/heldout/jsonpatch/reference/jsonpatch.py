import copy


class PatchError(ValueError):
    pass


def _tokens(pointer):
    if not isinstance(pointer, str) or (pointer and not pointer.startswith("/")):
        raise PatchError("bad pointer %r" % (pointer,))
    return [t.replace("~1", "/").replace("~0", "~") for t in pointer.split("/")[1:]]


def _index(token, size, allow_end):
    if token == "-":
        if allow_end:
            return size
        raise PatchError("'-' names no element")
    if not (token.isascii() and token.isdigit()) or (len(token) > 1 and token[0] == "0"):
        raise PatchError("bad array index %r" % (token,))
    index = int(token)
    if index > size or (index == size and not allow_end):
        raise PatchError("array index out of range")
    return index


def _get(doc, tokens):
    for token in tokens:
        if isinstance(doc, dict):
            if token not in doc:
                raise PatchError("no member %r" % (token,))
            doc = doc[token]
        elif isinstance(doc, list):
            doc = doc[_index(token, len(doc), False)]
        else:
            raise PatchError("cannot descend into a scalar")
    return doc


def _add(doc, tokens, value):
    if not tokens:
        return value
    parent, last = _get(doc, tokens[:-1]), tokens[-1]
    if isinstance(parent, dict):
        parent[last] = value
    elif isinstance(parent, list):
        parent.insert(_index(last, len(parent), True), value)
    else:
        raise PatchError("cannot add to a scalar")
    return doc


def _remove(doc, tokens):
    if not tokens:
        raise PatchError("cannot remove the whole document")
    parent, last = _get(doc, tokens[:-1]), tokens[-1]
    if isinstance(parent, dict):
        if last not in parent:
            raise PatchError("no member %r" % (last,))
        return parent.pop(last)
    if isinstance(parent, list):
        return parent.pop(_index(last, len(parent), False))
    raise PatchError("cannot remove from a scalar")


def _equal(a, b):
    if isinstance(a, bool) or isinstance(b, bool):
        return isinstance(a, bool) and isinstance(b, bool) and a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return a == b
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(_equal(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(map(_equal, a, b))
    return type(a) is type(b) and a == b


def apply_patch(doc, patch):
    doc = copy.deepcopy(doc)
    if not isinstance(patch, list):
        raise PatchError("a patch is a list of operations")
    for op in patch:
        if not isinstance(op, dict) or "op" not in op or "path" not in op:
            raise PatchError("an operation needs 'op' and 'path'")
        kind, path = op["op"], _tokens(op["path"])
        if kind in ("add", "replace", "test") and "value" not in op:
            raise PatchError("%s needs 'value'" % kind)
        if kind in ("move", "copy"):
            if "from" not in op:
                raise PatchError("%s needs 'from'" % kind)
            source = _tokens(op["from"])
        if kind == "add":
            doc = _add(doc, path, copy.deepcopy(op["value"]))
        elif kind == "remove":
            _remove(doc, path)
        elif kind == "replace":
            _get(doc, path)
            if path:
                _remove(doc, path)
            doc = _add(doc, path, copy.deepcopy(op["value"]))
        elif kind == "move":
            _get(doc, source)
            if source == path:
                continue
            if path[:len(source)] == source:
                raise PatchError("cannot move a value into one of its children")
            doc = _add(doc, path, _remove(doc, source))
        elif kind == "copy":
            doc = _add(doc, path, copy.deepcopy(_get(doc, source)))
        elif kind == "test":
            if not _equal(_get(doc, path), op["value"]):
                raise PatchError("test failed")
        else:
            raise PatchError("unknown operation %r" % (kind,))
    return doc
