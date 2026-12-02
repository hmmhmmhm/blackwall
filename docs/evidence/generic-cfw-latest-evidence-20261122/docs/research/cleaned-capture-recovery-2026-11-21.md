# Recovering a report after input cleanup

Previously, `recover-main` rejected a capture after `clean-capture` removed the verified firmware copies and deterministic fill files. Recovery now accepts the original main and optional boot paths, verifies the completed cleanup journal and original source/payload hashes, and checks the deterministic fill hashes without writing them back into the source capture. Missing files not covered by the completed journal, wrong original images, incomplete cleanup, and symlinks are rejected before output creation.

A real retained stock boot-to-first-frame capture had all four reproducible inputs removed. Supplying its original boot and main images allowed report reconstruction; the recovered first frame exactly matched the retained source and the dashboard passed. This is reconstruction of recorded observations, not a new firmware run. The generic suite passed 132 tests and the cleanup suite passed six; unit controls cover missing/wrong originals and incomplete cleanup. Original images and both reports remain. [Evidence](../data/cleaned-capture-recovery-2026-11-21.json).

Hash consistency is not a signature or authenticity guarantee; users must retain the original images and the cleanup journal. No physical hardware was accessed.
