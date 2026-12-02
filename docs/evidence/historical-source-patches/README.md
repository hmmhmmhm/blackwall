# Historical source reconstruction patches

These patches preserve source variants found in local research copies. They are
historical evidence, not replacements for current tools. A reconstructed source
file alone does not reproduce its original dependencies or execution results.

## Stock main placeholder board

`stock24-main-placeholder-board-recipe.json` reconstructs a local historical
board from the tracked stock board at the pinned commit in the recipe. Its edits
remove fields or replace them with a Boolean and the existing IMU fixture
placeholder; they do not add the 27-byte vendor startup value already present
in the base board. The placeholder board is incomplete and has not been run.
The existing base fixture's source history remains subject to review.

From the repository root, set `OUTPUT` to a new file path and run:

```sh
python3 - "$OUTPUT" <<'PY'
import hashlib, json, pathlib, subprocess, sys
recipe = json.loads(pathlib.Path('docs/evidence/historical-source-patches/stock24-main-placeholder-board-recipe.json').read_text())
base = subprocess.check_output(['git', 'show', recipe['base_commit'] + ':' + recipe['base_path']])
if hashlib.sha256(base).hexdigest() != recipe['base_sha256']:
    raise SystemExit('Base hash mismatch')
lines = base.decode('utf-8').splitlines(keepends=True)
for edit in reversed(recipe['edits']):
    lines[edit['start']:edit['end']] = edit['replacement']
result = ''.join(lines).encode('utf-8')
if hashlib.sha256(result).hexdigest() != recipe['result_sha256']:
    raise SystemExit('Result hash mismatch')
with open(sys.argv[1], 'xb') as output:
    output.write(result)
PY
```

## IOM adapter before the passive clock check

`verify-iom-adapter-before-clock-check.patch` reconstructs the source variant
that matches one retained historical Python cache under a filename-normalized
CPython 3.14 code-object comparison. The source variant came from a local
research copy; that comparison does not establish the cache's complete build or
execution environment. The original source and cache remain local.

Apply the patch in a disposable directory, starting from the version of
`tools/verify_iom_adapter.py` in commit
`8f6f606fb4a803bb0b2b7696cd916d3bef3fcaf3`:

- Base file SHA-256: `da2fe4dd926f89dea1c584d5affd9e38654a33272378e253ed13d27c2d24991c`
- Reconstructed file SHA-256: `1c863bf05a292ec50915975462f36bf26da4c9688b8aca7a1e3f7d27359a306b`

The patch removes the later passive-clock diagnostic check. Do not apply it to
the active checkout or treat the reconstructed version as a current test.

## Additional source variants

`reconstruction-recipes.json` records eleven more historical source variants.
Each entry identifies its exact Git base and expected output by SHA-256. Line
indices are zero-based and end-exclusive; apply edits in reverse order to the
base file split with line endings preserved. Replacement arrays contain the
complete lines to insert. Refuse a base or result whose hash does not match.
The recipes preserve source content only; they do not prove runtime behavior or
preserve the original file metadata.

For example, from a disposable directory, with `REPO` set to the repository
path and `NAME` set to a recipe's source basename:

```sh
python3 - "$REPO" "$NAME" <<'PY'
import hashlib, json, pathlib, subprocess, sys
repo = pathlib.Path(sys.argv[1]).resolve()
name = sys.argv[2]
recipes = json.loads((repo / 'docs/evidence/historical-source-patches/reconstruction-recipes.json').read_text())
entry, = [r for r in recipes['files'] if pathlib.PurePosixPath(r['source']).name == name]
base = subprocess.check_output(['git', '-C', str(repo), 'show', entry['base_commit'] + ':' + entry['source']])
if hashlib.sha256(base).hexdigest() != entry['base_sha256']:
    raise SystemExit('Base hash mismatch')
lines = base.decode('utf-8').splitlines(keepends=True)
for edit in reversed(entry['edits']):
    lines[edit['start']:edit['end']] = edit['replacement']
result = ''.join(lines).encode('utf-8')
if hashlib.sha256(result).hexdigest() != entry['result_sha256']:
    raise SystemExit('Result hash mismatch')
with open(name, 'xb') as output:
    output.write(result)
PY
```
