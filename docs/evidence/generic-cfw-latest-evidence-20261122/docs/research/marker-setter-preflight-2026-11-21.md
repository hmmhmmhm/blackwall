# Shared-board marker-setter preflight

The shared board uses three masked 32-byte patterns when recognizing a particular virtual MRAM marker setter. Shared-board preflight now reads the existing patterns and masks from the hash-verified assembled model, searches aligned candidate main code and reports bounded match counts and addresses. It does not duplicate the patterns in the new Python code. The dashboard includes these static results alongside the other shared-board inspection.

Each pattern had one aligned masked match in each of the retained stock 2.4, Faceclaw 38, Faceclaw 39 and Glassly images. A synthetic test verified that changing a wildcard preserves a match, changing a constrained byte removes it, and an odd-address match is excluded. The shared-board suite passed 17 tests and the generic suite passed 132. The actual CLI preflight reported the new results with `executed: false` and `compatibility: unknown`. [Results](../data/marker-setter-preflight-2026-11-21.json).

Matching a pattern does not prove the relevant path executes, the required register state is present, or a firmware is physically compatible. Fixed-PC bypasses and other model assumptions remain. This static check did not execute or modify firmware or access physical hardware.
