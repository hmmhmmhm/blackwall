# Firmware input and retained frame identity cross-check

The four main-image SHA-256 values in the retained P04 input audit match the corresponding values in all eight rows of the first-frame matrix (main-reset and boot-reset). Each of the eight retained `report.json` files under the local simulator directory also matches the report hash recorded in that matrix. This joins existing preflight and execution evidence by exact input identity without rerunning either experiment; it is not a new guest execution, provenance verification, package authenticity check, or physical compatibility result.

The latest P04 claim still has three stale source/test hashes (`blackwall`, `tools/generic_main_probe.py`, and `tests/test_generic_main_probe.py`). Their current behavior and the full claim require substantive review before updating the claim; hashes alone are not acceptance. P04 also depends on P03, whose public checkout, asset provenance, and host coverage remain open. The fixed-scope progress remains 13/100.

Sources: [input audit](../data/p04-current-input-revalidation-2026-11-21.json), [eight-run matrix](../data/generic-first-frame-four-image-matrix-2026-11-21.json), and [P03 crosswalk](p03-acceptance-crosswalk-2026-11-21.md).
