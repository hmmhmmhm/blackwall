# Same-condition virtual lockup comparison

A non-fault candidate and a candidate differing in one appended Thumb instruction were run using the same boot image, board model, runtime, observer configuration, and sampled limits. `compare-main` reported matching recorded conditions, observed main reset with verified context in both runs, `execution-observed` for the non-fault candidate and `cpu-lockup` for the UDF candidate. Neither generic run produced a frame. The comparison preserves the difference without asserting full boot or physical compatibility. [Evidence](../data/generic-lockup-matched-comparison-2026-11-21.json).

This is one controlled negative case and partial P08/P09 evidence. It does not establish arbitrary firmware compatibility or complete those gates.
