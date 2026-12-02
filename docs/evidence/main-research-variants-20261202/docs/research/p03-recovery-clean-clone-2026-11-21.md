# Local clean checkout after recovery changes

A local review candidate at commit `121cd3c128388792a834d90024f6fe97d6e6467c` was cloned into a new clean directory. On a macOS ARM64 host with Docker, its CLI ran a Faceclaw 39 main with the stock 2.4 boot fixture, shared experimental board, and explicit 30-second virtual touch scenario. Boot reset preceded main reset and the first detailed frame matched a separate guest-memory capture. The generic suite passed 112 tests. [Evidence](../data/p03-recovery-clean-clone-2026-11-21.json).

The capture's duplicate inputs and fills were removed through the guarded cleanup. The clean clone had no tracked, untracked, or ignored changes and was removed after confirming the local review commit remained available; its private cleanup record includes the observed volume free-space difference. The original inputs, capture, dashboard and local review candidate remain.

This is a clean local clone, not a public checkout or native Linux/Windows host. Public main was `0f6c94fbbb7681b48faecfa8566e692f874e8dd4` when checked and does not contain the candidate. The partial sensitive-data scan of the new files is not a complete publication audit. P03 remains unverified.
