# Fixture fingerprint audit

The [fixture provenance tool](../../tools/audit_fixture_provenance.py) compares AES and advertising fields in a board model with separately supplied reference files. It reports lengths, SHA-256 hashes, case labels and equality results. Case labels are copied from the input and could contain sensitive text, including fixture bytes; errors may include supplied file paths. Review all output and errors before sharing them.

Run `python3 tools/audit_fixture_provenance.py --help` for the three required input paths. The AES reference must contain a `cases` list. Each case has a `case` name and a `pairs` list of exactly 32 objects; each object has a 36-byte `command` and a 23-byte `reply`, encoded as hex strings. The board must contain exactly one `aesInitializationHex` and one `advertisingInitializationHex` field. The advertising reference must contain exactly one `advertisingInitializationHex` field. No reference files are bundled with this tool.

Matching bytes can support an investigation of provenance. They do not establish a license, redistribution rights, or the absence of identifying data. Zero-valued command-key fields alone do not establish that the remaining data is safe to publish.

The tests use synthetic byte sequences and can run without hardware or external references:

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -p test_fixture_provenance.py -v
```
