# First-frame comparison input timing correction

The original comparator checked model settings and virtual packet content but did not check the recorded touch `start_ticks`. Startup uses a sampled virtual-time stop, so the same requested duration does not guarantee that input was injected at the same virtual time. The comparator previously reported matching conditions despite differing input times. Its old result files are retained as historical output but must not be used as proof of a controlled comparison.

The comparator now requires present, nonnegative, equal integer start ticks as well as the existing conditions; it reports both recorded times. No tolerance is assumed. Equal time alone still does not prove identical execution or internal state. A regression test failed before the change; 38 comparison, frame and workbench tests passed after it.

Reprocessing the existing captures produced these results:

| Pair | Difference in input time | Different pixels | Corrected expectation |
| --- | ---: | ---: | --- |
| Mutation baseline / candidate | 400 µs | 5,147 | Incomparable |
| Faceclaw 39 / Faceclaw 38 | 39,027 µs | 0 | Incomparable |
| Faceclaw 39 / Glassly-derived | 24,300 µs | 0 | Incomparable |

The pixel observations remain valid for their respective captures; the earlier assertions of matched comparison conditions do not. See [report hashes and values](../data/first-frame-stimulus-timing-audit-2026-11-21.json). Next, investigate a deterministic virtual-time trigger or another explicitly justified comparison contract before claiming a matched-condition result.
