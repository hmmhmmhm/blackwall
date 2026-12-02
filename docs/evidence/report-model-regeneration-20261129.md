# Report model regeneration evidence

The local retention inventory found 531 copies of each of two report models with the digests below. The copies were referenced by their report assets, so this observation does not justify removing them. The source models and report generator are tracked in this repository.

| Generated report model | SHA-256 |
| --- | --- |
| `g2-temple-assembly.glb` | `35053229c7a40e07a8a66c5d8fbec53279cad1a5c5d8abb6958ccadebacd9908` |
| `g2-temple-board.glb` | `37c9623d39e0388cf5f3aaa7cde732934f11ac904ad92ed6e98af471521dfe36` |

From the repository root, this command generates both assets in a temporary directory and checks their hashes. The temporary outputs are removed when the command finishes; existing reports are not changed.

```sh
PYTHONDONTWRITEBYTECODE=1 python3 - <<'PYCODE'
import hashlib
import sys
import tempfile
from pathlib import Path

root = Path.cwd()
sys.path.insert(0, str(root / 'tools'))
from blackwall_report import isolate_observed_soc

expected = {
    'g2-temple-assembly.glb': '35053229c7a40e07a8a66c5d8fbec53279cad1a5c5d8abb6958ccadebacd9908',
    'g2-temple-board.glb': '37c9623d39e0388cf5f3aaa7cde732934f11ac904ad92ed6e98af471521dfe36',
}
with tempfile.TemporaryDirectory() as folder:
    for name, digest in expected.items():
        output = Path(folder) / name
        source = root / 'web/prototypes/board-model-bw590' / name
        isolate_observed_soc(source, output)
        actual = hashlib.sha256(output.read_bytes()).hexdigest()
        if actual != digest:
            raise ValueError(f'{name}: expected {digest}, got {actual}')
        print(f'{name}: {actual}')
PYCODE
```

The check was performed against generator SHA-256 `1eaa6bdeb3a17004851fe372760ee6fb1954f90005cd1c76de39315e6e5bdc9e`. It verifies these two generated files only, not an entire report or its dependencies. The source board model is an approximation based on photographs; see its [description](../../web/prototypes/board-model-bw590/README.md) for its scope and limitations.
