# Faceclaw 39-derived candidate frame

The `faceclaw39-candidate` frame variant accepts a modified candidate when supplied with the exact reviewed Faceclaw 38 reference, exact Faceclaw 39 baseline and pinned Faceclaw 39 patch manifest. Candidate vectors, parser and required runtime anchors remain checked; these static checks do not guarantee compatibility. The complete pinned patch manifest hash is verified, not just selected manifest fields.

A Faceclaw 39-derived virtual candidate branched from `0x601a6c` to appended code at `0x7df7f0` and returned to `0x601a70`. Boot reset, main reset, appended code and return were observed in order. The 576×288 frame matched captured guest SRAM. A changed baseline and a changed parser anchor were rejected in preflight; a synthetic manifest with matching fields but a different hash was rejected by a regression test. The frame CLI, experiment, workbench and comparison suites passed 70 tests. [Evidence](../data/faceclaw39-candidate-frame-2026-11-21.json).

The complete manifest-hash check was added after the recorded guest run and verified separately with preflight; the run's recorded manifest hash matched the pinned hash. The scenario uses virtual touch and UART responses, and does not establish physical compatibility or arbitrary CFW support.
