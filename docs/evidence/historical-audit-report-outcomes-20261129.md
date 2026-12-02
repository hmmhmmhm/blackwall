# Historical audit report outcome index

The accompanying JSON index preserves selected outcome fields from 153 local `report.json` files reviewed on 2026-11-29. Each record has an arbitrary index number and the SHA-256 digest of its complete source file. Repeated source digests represent separate local files with identical content. The source files remain in place.

Only a boolean `passed` field was required for inclusion. Where present and within the reviewed values, the index also preserves the integer schema version, a separate execution outcome, and the case, scenario, and boundary labels. The index also includes selected reported boolean facts, semantic-validation outcomes, and bounded observation counts and stop reasons where available. Raw observations, identity details, paths, and error or diagnostic text are omitted. A missing optional field in the index does not prove that it was absent from the original.

These are values reported by historical files, not independently verified results. A reported pass does not establish overall project readiness, physical-device behavior, or the success of any later run. No underlying experiment was rerun for this index. The source files' full context, provenance, and redistribution status remain under review.
