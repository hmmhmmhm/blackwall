# Static firmware anchor comparison

The [anchor comparison tool](../../tools/compare_firmware_anchors.py) compares byte windows from a reference firmware image against a candidate image. It reports the reference and candidate SHA-256 hashes, profile field names, addresses, match offsets and ambiguity. Input file paths may appear in error messages; review output and errors before sharing them.

Run `python3 tools/compare_firmware_anchors.py --help` for required inputs. The profile must contain `main_sha256` matching the reference image. The tool treats every integer in nested JSON objects that falls within the reference image address range as a potential anchor, even if the field is unrelated metadata. It does not inspect values inside arrays or verify that a field is actually an address. The optional window defaults to 32 bytes; a window below 8 bytes is rejected when at least one anchor is compared. Firmware inputs are supplied separately.

An exact byte-window match is a static hint. It does not establish that the target code executes, that the ABI or runtime state matches, or that a hook is safe to reuse. A repeated window is reported as ambiguous even when one match is at the original offset.

Tests use synthetic bytes and require no device or firmware image:

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -p test_firmware_anchor_compare.py -v
```
