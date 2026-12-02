# Cross-family MRAM marker signature experiment

This private Renode experiment extends the preceding GPIO, XIP, IOM6 and controller signature prototypes. The model provides a synthetic cleared OTA marker; it does not read or write physical MRAM. No production model or CLI was changed.

| Run | Observed result |
| --- | --- |
| Stock 2.4 | One startup marker read and two setter marker reads passed; execution later stopped on an IOM6 `spi-peer-word-mismatch`. This is not a completed boot or screen result. |
| Stock, one setter signature byte changed | Startup passed; the first setter access was rejected by the MRAM guard. |
| Faceclaw 39 | One startup and two setter reads observed; no model fault reported before the 15-second virtual limit. |

The setter prototype matches 32-byte masked instruction windows while retaining marker-address and register checks. Each of the three patterns had a unique aligned match in the four inspected images. This bounded observation does not establish uniqueness in other images or prevent false matches. The startup pattern is shorter and also requires further collision analysis. One negative mutation is not an exhaustive safety test. Program-counter inspection and the synthetic marker profile are model assumptions, not evidence of real hardware behavior.

Run details, hashes and paths: [structured evidence](../data/marker-signature-prototype-2026-11-21.json). Diagnostic source, logs and inputs remain in the local simulator directory. Further work must inspect the IOM6 peer mismatch before drawing conclusions about a shared board model.
