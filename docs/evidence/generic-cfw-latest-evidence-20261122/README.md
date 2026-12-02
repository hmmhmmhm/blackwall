# Latest recorded generic boot claim evidence

This snapshot preserves most file versions cited by the latest P01, P02, and P04 entries in the historical local claim ledger. Three source and test files were recovered from an earlier local Git commit because the current working files differ from the recorded hashes. Source and tests here are evidence, not the active implementation. Firmware inputs and complete virtual captures are not included.

From the repository root, check the preserved hashes and historical prerequisite relationships with:

```sh
python3 tools/cfw_progress.py report \
  --claims docs/evidence/generic-cfw-latest-evidence-20261122/claims.json \
  --evidence-root docs/evidence/generic-cfw-latest-evidence-20261122
```

P01 passes the recorded hash checks in this snapshot. P02 and P04 remain unverified because three raw evidence files containing local paths and one source file containing firmware-derived signature candidates are omitted pending review. Redacted reading copies of the three local-path files are provided in `redacted-views/`; their hashes intentionally do not match the original claims. The omitted `tools/shared_board_preflight.py` evidence file remains in the local original workspace; its distribution basis is unresolved and no replacement is claimed to match its recorded hash. P04 also lacks a verified P03 prerequisite. These points concern only the historical tracker scope, not overall project completion. File hashes and reviewer labels do not prove the underlying observations or physical-device behavior.

The complete historical ledger, including earlier superseded claims that may require different file versions, is retained separately in `docs/evidence/generic-cfw-claims-20261122/`.

The generic first-frame comparator and its synthetic tests are retained here as
additional evidence. From the repository root, run the focused tests with:

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=tools python3 -m unittest discover \
  -s docs/evidence/generic-cfw-latest-evidence-20261122/tests \
  -p test_generic_first_frame_comparison.py
```

This uses dependencies from this snapshot and the repository's `tools/`
directory. It does not execute firmware or reproduce comparisons of the omitted
captures, and it does not establish that the main CLI includes this comparator.

The snapshot also retains the historical generic capture cleanup tool and its
tests to explain the cleanup journals. The tool deletes inputs when run; the
tests use synthetic files in temporary directories and do not validate deletion
of real captures. Its presence here does not establish that any existing capture
is safe to clean or that removed inputs can be recovered.

The `docs/data/` snapshot includes historical frame comparison audits,
responsive layout measurements and a cleaned-capture recovery summary. Their
reported test, recovery and browser results are records of earlier checks; they
have not been repeated as part of retention. The recovery summary does not
establish that the original inputs are currently available.

`docs/getting-started/generic-firmware-probe.md` retains the later local
worktree's guide as historical documentation. Its instructions and relative
links describe that worktree and may depend on files not included here.

`docs/data/generic-cfw-work-journal-aggregate.json` records counts from a
historical local work journal without copying its task details or local paths.
These are self-reported entries, not independent proof of completed work. The
original journal remains in the local workspace and a private same-volume copy.

`docs/data/capture-input-integrity-aggregate-20261129.json` summarizes a later
read-only check of selected local capture manifests. It omits local paths and
input bytes. Its cleanup-record matches do not prove that removed inputs can be
recovered or that the recorded data is authentic.

`docs/data/cleanup-input-availability-aggregate-20261129.json` summarizes a
separate review of removed-input records across 271 local cleanup journals. It
distinguishes byte matches, in-memory recovery checks and inputs not found
within the checked scope; it does not establish complete capture recoverability.

`docs/data/uniform-sram-evidence-aggregate-20261129.json` summarizes a bounded
review of selected uniform memory observations. The raw evidence remains local;
uniform contents alone do not establish its origin or experiment role.

In a local read-only check on 2026-11-29, the retained comparator loaded 102 of
104 selected capture directories containing the named first-frame artifacts.
Two did not pass its combined model-passed and validated-first-frame gate. A
separate read-only inspection found first-frame records in both models, but the
models' `passed` values were false. The captures remain outside this snapshot.
This was not a pairwise comparison or a firmware execution.
