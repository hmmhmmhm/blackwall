# Frame failure entry provenance

> Historical research record. References to current behavior, tests and browser or simulator observations describe the original experiment and were not revalidated during retention. Original captures and generated reports are not included here.

When a failed frame witness claims boot or main entry observations, the report builder now requires the witness to match retained observer records before displaying those stages. An unreached entry may remain recorded with zero hits and zero sequence; it is not promoted to a successful stage. Failed captures with no entry claims remain supported.

The frame workbench, scenario, comparison and CLI suites passed 68 tests, including altered and missing observer records and an unreached-main control. A retained UDF failure was replayed successfully into a fresh report after the entry-record check. This is report integrity verification, not a new guest execution or physical-hardware validation. P09 remains unverified.
