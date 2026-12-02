# Historical P04 evidence snapshot

This snapshot preserves files cited by the latest local P04 claim and its P01 prerequisite as they existed for those claims. Source and test files are historical evidence, not the active implementation. They may lack later fixes and must not be used to operate hardware. The referenced experiments were virtual; their results do not establish physical compatibility or complete boot readiness.

From the repository root, inspect the historical claims and dependency status:

```sh
python3 tools/cfw_progress.py report \
  --claims docs/evidence/generic-cfw-p04/claims.json \
  --evidence-root docs/evidence/generic-cfw-p04
```

The tracker marks P04 unverified because one evidence file containing a local temporary path is omitted, and its P02 and P03 prerequisites are not included in this snapshot. A redacted reading copy is in `redacted-views/`; its hash intentionally differs from the original claim. The separate P02 snapshot records a different version of one cited file and cannot simply be combined into this evidence root. This result is not an overall project completion score. Matching hashes and a reviewer name do not prove that observations are correct. Full captures and firmware inputs are not included.
