# Historical P02 evidence snapshot

This snapshot preserves files cited by the latest local P02 claim and its P01 prerequisite as they existed for those claims. The source and test files are historical evidence, not the active implementation. They may lack later fixes and must not be used to operate hardware. The accompanying reports describe bounded virtual experiments; they do not establish physical compatibility or full boot readiness.

From the repository root, verify the preserved evidence hashes and historical scope dependencies:

```sh
python3 tools/cfw_progress.py report \
  --claims docs/evidence/generic-cfw-p02/claims.json \
  --evidence-root docs/evidence/generic-cfw-p02
```

The resulting P01 and P02 points apply only to the historical tracker scope. Matching hashes and the recorded reviewer do not prove the truth of the underlying observations. Full captures and firmware inputs are not included; the historical evidence refers to those separately retained artifacts.
