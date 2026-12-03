# Contributor tests

This guide runs the repository's Python `unittest` suite in a new virtual environment. The setup uses the project's local wheel bundle, verifies both wheel hashes, and installs with pip offline. It does not need firmware, private captures, Docker, or Renode for the default unit suite.

## Supported offline environment

The pinned wheel set currently supports macOS arm64 with Python 3.14. The setup script checks the host, Python version, wheel filenames, and SHA-256 hashes before creating the environment. The lock is in [`tools/simulator-wheels.json`](../../tools/simulator-wheels.json); the installer is [`tools/setup_simulator.py`](../../tools/setup_simulator.py).

From the repository root, create a new output path outside Git. Set `blackwall_assets` to the local Blackwall simulator support directory. The example adds a timestamp and process ID so each run gets a fresh path.

```sh
python3 --version
uname -sm

blackwall_assets="$HOME/Library/Application Support/Blackwall/simulator"
blackwall_test_root="$blackwall_assets/contributor-tests-$(date +%Y%m%d-%H%M%S)-$$"

python3 tools/setup_simulator.py \
  --wheels "$blackwall_assets/wheels/macos-arm64-py314-01" \
  --output "$blackwall_test_root/venv"

mkdir -p "$blackwall_test_root/tmp"
TMPDIR="$blackwall_test_root/tmp" \
  "$blackwall_test_root/venv/bin/python" -B -m unittest discover -s tests
```

The setup requires these exact packages:

| Package | Version | SHA-256 |
| --- | --- | --- |
| Unicorn | 2.1.4 | `d6c93e0f60328d8f4a1792af3f834137a28050fcc2305f2ec01efe8558a9844e` |
| Capstone | 5.0.9 | `fc269c5082e17d7f9f265cd6980e2fdc6ab572df913951d76db0357e06b8001d` |

`setup_simulator.py` uses `--no-index` and `--require-hashes`; it does not download packages. If a wheel is missing or has the wrong hash, it stops before installing. A plain system Python may not have Unicorn or Capstone; run the suite with the new environment's `bin/python` shown above.

## What the command runs

This command discovers Python `unittest` tests under `tests/`. It does not run the separate JavaScript `.test.mjs` files or C# Renode fixtures. It also does not install firmware, start a physical device, or require a Docker service.

Some tests use saved private captures or pinned firmware if their local files or opt-in `BLACKWALL_*` variables are present. Renode integration checks require their explicit `BLACKWALL_RENODE_*_UNIT=1` flags and the pinned Docker image. Without those prerequisites, those tests report as skipped; do not point them at unrelated captures or enable them just to reduce the skip count. Skips vary by host and available private inputs.

On macOS arm64 with Python 3.14.4, this command passed **575 tests with 13 skipped** on 2026-12-03. Treat the count as a snapshot: optional inputs, host support, and future tests can change it. Use the test runner's final summary to distinguish failures from skipped tests.

## Common setup errors

- `This wheel set requires macOS arm64 and Python 3.14`: use that host and interpreter, or arrange a separately reviewed wheel lock for the target platform.
- `Missing pinned wheel`: check the `--wheels` directory against the filenames in `tools/simulator-wheels.json`.
- `Wheel SHA256 mismatch`: restore the exact wheel bundle; do not bypass the hash check.
- `No module named 'unicorn'` or `No module named 'capstone'`: confirm that the test command uses `blackwall_test_root/venv/bin/python`, not the system interpreter.

The repository's broader firmware and private-capture workflows have separate prerequisites. See the [fresh simulator workspace guide](../getting-started/fresh-simulator-workspace.md) for those execution workflows.
