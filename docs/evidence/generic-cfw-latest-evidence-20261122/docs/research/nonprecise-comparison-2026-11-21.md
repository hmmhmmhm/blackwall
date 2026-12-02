# Explicit nonprecise input timing

The runner previously omitted `precise_input_start` when false, while the first-frame comparator required an explicit boolean. New runs and preflight now record `false` when the precise timer is disabled; they do not include a timer-script hash in that mode. Existing reports remain unchanged and missing settings remain incomparable.

A real stock 2.4 virtual main-reset run without a precise timer observed a same-event guest-memory-matched first detailed frame. Running the comparison CLI against that capture itself with `--expect equal` returned success, matched conditions and zero changed pixels. This self-comparison exercises the capture and CLI; it does not establish cross-run timing or physical behavior. The generic suite passed 126 tests. The report and source image remain; the verified duplicate input and fills were cleaned. [Evidence](../data/nonprecise-comparison-2026-11-21.json).

The change adds only an explicit metadata value; runtime execution, observer configuration and classification are unchanged. Previous P02 virtual matrix evidence retains its recorded runtime and input hashes.
