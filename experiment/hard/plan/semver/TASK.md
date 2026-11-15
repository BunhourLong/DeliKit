# Version ranges

`semver.py` checks plugin versions against the version ranges that plugin
authors write in their manifests. Authors copy those ranges from `package.json`
files, so a range must mean exactly what it means to npm.

Implement in `semver.py`:

- `satisfies(version, range)` returns `True` or `False`: the same answer as
  `semver.satisfies(version, range)` in node-semver, the `semver` package npm
  uses (https://github.com/npm/node-semver), with its default options (no
  `loose`, no `includePrerelease`). As there, an invalid version or an invalid
  range gives `False`, not an error.
- `compare(a, b)` returns `-1`, `0` or `1`: the same answer as
  `semver.compare(a, b)`. An invalid version raises `ValueError`.

Both arguments are always strings.

Python standard library only. Do not run `node`, `npm` or any other program.
Include tests that demonstrate the behaviour. Run
`python3 -m unittest discover -v`. Do not inspect any held-out evaluator outside
this directory.
