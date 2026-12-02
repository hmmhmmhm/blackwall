# Latest recorded generic boot claim evidence

> Historical local draft retained for its record. Its statement that only three source records were omitted is incomplete: the later review also omitted a source containing unresolved firmware-derived signature candidates. Use the current evidence snapshot README for the current scope. The checks described below were not repeated here.

This snapshot preserves the file versions cited by the latest P01, P02, and P04 entries in the historical local claim ledger. Three source and test files were recovered from an earlier local Git commit because the current working files differ from the recorded hashes. Source and tests here are evidence, not the active implementation. Firmware inputs and complete virtual captures are not included.

From the repository root, check the preserved hashes and historical prerequisite relationships with:

```sh
python3 tools/cfw_progress.py report \
  --claims docs/evidence/generic-cfw-latest-evidence-20261122/claims.json \
  --evidence-root docs/evidence/generic-cfw-latest-evidence-20261122
```

P01 passes the recorded hash checks in this snapshot. P02 and P04 remain unverified because three source records containing local paths are omitted. Redacted reading copies are provided in `redacted-views/`; their hashes intentionally do not match the original claims. P04 also lacks a verified P03 prerequisite. These points concern only the historical tracker scope, not overall project completion. File hashes and reviewer labels do not prove the underlying observations or physical-device behavior.

The complete historical ledger, including earlier superseded claims that may require different file versions, is retained separately in `docs/evidence/generic-cfw-claims-20261122/`.
