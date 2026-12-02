# Board anchor evidence with a visible firmware change

Reconstructed the previously recorded Faceclaw 38 diagnostic candidate from the preserved original and recorded branch and appended bytes; its SHA-256 matched the prior `d2e585...` input. Ran it from the virtual stock boot image using `--reference-main` and the existing precise 30-second input scenario. Both boot and main reset were observed, and its first detailed guest frame matched the same-event guest-memory snapshot.

The integrated check reported all 22 configured PC windows as matching, although the candidate changed an instruction outside those windows. Against the previously retained baseline under matching recorded model, timing and stimulus conditions, the first detailed frame differed in 5,147 of 165,888 pixels. This demonstrates why matching selected windows is not a compatibility or behavior guarantee. Matching recorded settings do not prove identical internal state; the comparison does not validate physical hardware.

The original, retained baseline, result and frame artifacts are preserved locally. The generated input and fills were removed after checking hashes. [Structured evidence](../data/reference-visible-frame-2026-11-21.json) includes the reconstruction recipe, comparison, cleanup and report hashes.
