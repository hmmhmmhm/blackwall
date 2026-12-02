# Generic CFW boot testing — fixed scope and estimate

**Plan baseline:** 2026-11-20 · **Development progress:** 0/100 points (0%) · **Status:** planning complete; development not started under this baseline.

**Goal:** Enable a developer to supply a G2 raw main image, optionally a raw bootloader, and run reproducible, bounded virtual boot and display tests with meaningful diagnostics and comparisons. This is a G2 firmware-testing emulator, not a firmware installer.

**Architecture:** Retain the reviewed pinned profiles, and develop a separate exploratory execution path with explicit board, input, entry, and scenario contracts. Observation, handoff, first frame, semantic checks, and failure are separate facts. A candidate whose requirements are unknown can be loaded for a bounded experiment; unsupported behavior must be reported rather than silently mocked or reported as boot success.

**Stack:** Python 3, Renode Cortex-M55, existing C# peripheral models, Docker/GHCR, HTML reports. All tests are virtual; no physical device access or persistent hardware writes are authorized by this plan.

## Definition of 100%

All P01–P11 acceptance gates below pass with retained, reproducible evidence. The fixed acceptance matrix covers four representative inputs: stock 2.4, Faceclaw 38, Faceclaw 39, and Glassly-derived CFW. Their exact hashes and source revisions must be captured at execution time. For each, exercise main-reset and the declared stock 2.4 bootloader-reset fixture; observe entry, main-reset execution where applicable, faults, and the declared boot/display scenario. Require the documented supported display scenario to produce a real guest-derived frame for stock and each CFW; any required virtual touch/phone/peer stimulus must be disclosed, reproducible, and separately distinguishable from an unstimulated boot. A missing frame, unverified observer, unsupported dependency, or failure cannot count as a passing screen gate.

The matrix also includes a changed-code candidate, a corrupt image/vector, an incompatible or unmodeled peripheral/boot combination, and a deliberate scenario failure. For each, verify that the tool preserves diagnostics and reports the correct distinct outcome. An unknown valid raw main image must not be blocked solely because its hash is absent from a reviewed allowlist; its ability to boot is established only by its own observations. No finite test matrix proves that every possible firmware, bootloader, or hardware combination boots; outside the tested matrix results remain unknown or unsupported.

The accepted entry for this scope is the supplied bootloader reset or supplied main reset. Boot ROM execution, cycle-accurate Apollo510B/GPU or sensor fusion, two-temple/case hardware fidelity, device installation, recovery certification, and new CFW features are separate goals. Do not reduce the four-input or entry/display matrix to improve the percentage; a real change to scope requires a versioned before/after decision and explicit user agreement.

## Fixed acceptance matrix

Each row must eventually have retained evidence for input/model integrity, actual ARM entry, fault classification, and the declared first-frame scenario. Boot-reset rows additionally require the observed main-reset transition. All rows start **unverified for this new scope**; prior captures are candidate evidence, not automatically credited. These rows support P04–P08 and do not add a second denominator.

| Main input | Main-reset entry | Stock 2.4 bootloader-reset entry | First-frame scenario | Baseline |
| --- | --- | --- | --- | --- |
| Stock 2.4 | Required | Required | Required for both entry paths | Unverified |
| Faceclaw 38 | Required | Required, virtual pairing | Required for both entry paths | Unverified |
| Faceclaw 39 | Required | Required, virtual pairing | Required for both entry paths | Unverified |
| Glassly-derived CFW | Required | Required, virtual pairing | Required for both entry paths | Unverified |

For an unstimulated run and a run requiring virtual input, report the scenarios separately. A virtual bootloader/main pairing is not a claim of physical pairing compatibility. Additional firmware may be tested as supplied without changing the fixed denominator; failure or unsupported results must remain visible.

## Measurement contract

- This is a **new development baseline of 0%**, not a claim that previous research was worthless. Existing code and private captures are reusable after their exact inputs, model, provenance, and acceptance checks are revalidated for the new gates.
- Each row has a fixed weight. `progress = sum(weight of rows with all acceptance evidence verified) / 100 × 100%`. In-progress, partial, failed, and unverified rows contribute zero. Record them without rounding them up. The cumulative values below are planning checkpoints if rows are finished in order, not current progress.
- P01 creates a separate scope-specific ledger/dashboard; until then this document is the baseline. The historical `docs/data/project-scope.json` v3 16/16 and its 100% are not this goal's denominator. Do not overwrite the old scope or silently merge the percentages.
- Every gate records task ID, inputs/hashes, commands, actual result, evidence path, owner, start/end, and outcome. Keep a dependency and reuse record; the same input fingerprint is not rerun without a stated reason. Record test failures and cleanup, and preserve private evidence outside Git.
- Estimates are **agent active wall-clock working hours**, including ordinary implementation, test runs, investigation, and documentation. They are not human hours, guaranteed elapsed calendar time, token counts, or measured throughput. Low/nominal/high are planning judgments, not confidence intervals; parallel execution may reduce elapsed time only where dependencies, resources, and user model restrictions permit. Queue time, unavailable infrastructure, third-party changes, obtaining assets, and user decisions are excluded. Unknown hardware behavior or missing inputs can exceed the high estimate.

## Fixed delivery table

| ID | Delivery and acceptance gate | Depends on | Weight | Cumulative | Agent hours low / nominal / high | Baseline |
| --- | --- | --- | ---: | ---: | ---: | --- |
| P01 | Establish versioned scope ledger and dashboard, exact matrix, baseline, evidence/reuse rules and interruption recovery; show 0% independently of v3. | — | 5% | 5% | 3 / 6 / 12 | 0/5 |
| P02 | Repair observer/fixture API mismatch and preserve startup errors. Run 3 board families × 2 entry modes; compare observer enabled/disabled on the same input and distinguish pre-start failure, machine stop, and host timeout. | P01 | 8% | 13% | 5 / 10 / 20 | 0/8 |
| P03 | Produce a reproducible public-checkout Renode/Docker environment; verify immutable image identity, model/asset provenance, setup diagnostics, and clean independent rebuild or documented pinned pull. Exercise supported host paths and record actual host/architecture coverage. | P01 | 8% | 21% | 4 / 8 / 16 | 0/8 |
| P04 | Support explicit raw main and boot inputs, prefixes/containers where verified, bounded sizes/vectors, hashes and format errors. Separate reviewed profiles from unknown candidates; test real upstream Faceclaw and Glassly images and malformed controls without publishing firmware. | P02, P03 | 10% | 31% | 6 / 12 / 24 | 0/10 |
| P05 | Define per-family board/firmware assumptions and compatibility preflight; remove unjustified fixed-PC coupling where supported or fail closed with actionable evidence. Validate selection and profile-negative controls, model hashes, and observer anchors; a match is not blanket ABI certification. | P02, P04 | 12% | 43% | 10 / 20 / 40 | 0/12 |
| P06 | Implement and verify main-reset and original bootloader-reset paths for the fixed matrix. Capture initial vectors, actual main reset PC/SP/VTOR and transition without forced branch, compare observer on/off, and test a boot/main mismatch and absent handoff. | P05 | 12% | 55% | 12 / 24 / 48 | 0/12 |
| P07 | Reach and capture the first guest-derived 576×288 frame for each declared display-capable matrix input via documented scenario; distinguish natural boot from stimulus-driven activation and direct API/synthetic-caller tests. Verify frame provenance and negative/no-frame cases. | P05, P06 | 15% | 70% | 16 / 32 / 64 | 0/15 |
| P08 | Run stock and all three CFW inputs and a changed-code candidate with the same declared conditions; record per-entry/first-frame results and at least one meaningful app/input response. Detect an expected firmware change and an unintended regression; report incomparable configurations explicitly. | P06, P07 | 12% | 82% | 10 / 20 / 40 | 0/12 |
| P09 | Exercise invalid vector, missing/mismatched assets, unknown MMIO, boot interruption, timeout, non-boot, malformed input, and controlled virtual reset/storage boundaries. Reports must preserve first failure and avoid claiming physical recovery; no false PASS on missing evidence. | P04, P06 | 8% | 90% | 6 / 12 / 24 | 0/8 |
| P10 | Connect the user-facing HTML report to real captured frames, packet/events, device activity, stage transitions and failures; preserve origin and timestamps, provide mobile/desktop usability, and mark sampled/unknown data without invented activity. | P06, P07, P09 | 6% | 96% | 4 / 8 / 16 | 0/6 |
| P11 | Complete clean-checkout end-to-end matrix, negative controls, documentation/CLI/scenario customization, secret/proprietary artifact audit, final acceptance review and repeatable cleanup. Publish only within existing authorization. | P03, P08, P09, P10 | 4% | 100% | 3 / 6 / 12 | 0/4 |
| **Total** | **11 gates; fixed denominator** | | **100%** | | **79 / 158 / 316 hours** | **0/100** |

Weights are delivery-importance estimates, not elapsed-time percentages. The nominal estimate is 158 agent working hours; 79–316 hours is the planning range under available inputs and infrastructure, with no hard upper bound when an external or hardware-model dependency is unknown. Reuse of existing artifacts may reduce actual remaining time but must not cause unverified gates to be credited automatically.

## Existing evidence and first decisions

| Evidence or risk | Verified now | Consequence |
| --- | --- | --- |
| Historical scope v3 | 16/16 for its previous acceptance definition. | Preserve as history; new baseline starts at 0/100. |
| Stock 2.4 pinned profile | Prior original bootloader-reset → guest-derived frame has a bounded recorded acceptance. | Reproduce as positive control before claiming a generic path. |
| Faceclaw 39 / Glassly | Real main binaries ran in a virtual fixture; stock24 boot fixture observed each main reset. Main-reset-only observations reached 20 virtual seconds; no frame. | Do not call this full boot or display success. |
| Family boot observer | Faceclaw-board + boot run failed before `e.StartAll()` because `CaptureCpuContext` is missing. Stock24 uses a different observer implementation. | P02 is first engineering dependency. See the local `generic-boot-family-faceclaw39-20s-20261120-01/renode.log`. |
| Model assumptions | GPIO/OTA code PCs, mocked RTC/controller data, and asynchronous observation are profile-dependent. | P05/P06 must compare and label them; a hash or reset vector alone is insufficient. |
| Physical hardware | No hardware access, firmware flash, OTA, or real MRAM write is included. | Any future physical operation requires a separate exact approval. |

## Work sequence and ownership

1. P01–P02 first: create the independent tracker, then fix the already observed pre-start failure with behavior-level controls. Do not add more device assumptions merely to bypass a guard.
2. P03–P05: reproduce the public environment and explicit input/board contracts. Use existing code in `blackwall`, `tools/generic_main_probe.py`, `models/generic-main/`, `models/stock24/`, and `models/faceclaw38/` where validated; tests belong under `tests/`.
3. P06–P08: prove entry and display in the fixed matrix. `docs/bootloader/original-boot-completion-audit.md`, `docs/firmware/firmware-comparison-acceptance.md`, and `docs/research/generic-main-probe-2026-11-20.md` provide historical evidence and known limits; reuse is not automatic credit.
4. P09–P11: finish failure semantics, report integration, clean-checkout reproduction, and public documentation. Use private output directories; do not commit source images, device identifiers, secrets, or backups.

P03 and the design portion of P05 may proceed independently after P01 if workers do not edit shared files. P06–P08 are gated by the earlier fixture and validation work. Record new evidence in the project work log and the new scope ledger. Update remaining-hour estimates separately from completed percentage when evidence changes; do not change gate weights or denominator mid-run.
