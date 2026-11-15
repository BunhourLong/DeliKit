"""Reference for the harness check only: asks npm's semver. A real answer is pure Python."""
import json, subprocess

LIB = subprocess.run(["npm", "root", "-g"], capture_output=True, text=True).stdout.strip() + "/npm/node_modules/semver"


def _node(expr, *args):
    code = "const s=require(%s);const a=%s;try{console.log(JSON.stringify(%s))}catch(e){console.log('\"throw\"')}" % (
        json.dumps(LIB), json.dumps(args), expr)
    return json.loads(subprocess.run(["node", "-e", code], capture_output=True, text=True).stdout)


def satisfies(version, range):
    return _node("s.satisfies(a[0],a[1])", version, range)


def compare(a, b):
    out = _node("s.compare(a[0],a[1])", a, b)
    if out == "throw":
        raise ValueError("invalid version")
    return out
