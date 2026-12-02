# Generic device-touch screen matrix

The opt-in generic touch scenario was exercised with stock 2.4, Faceclaw 38, Faceclaw 39 and Glassly-derived main images. For each, a direct main-reset run and a stock 2.4 boot-reset run observed main reset and captured a 576×288 frame matching the paused guest SRAM snapshot. Boot-reset cases additionally observed boot reset before main reset. The Faceclaw 39 runs were reused from the existing integration evidence; the other six runs are new. Exact firmware, model, scenario and frame hashes and cleanup are in [the evidence](../data/generic-touch-four-image-matrix-2026-11-21.json).

| Main image | Direct main reset | Stock 2.4 boot reset | Completed captures at stop |
| --- | --- | --- | --- |
| Stock 2.4 | Guest frame matched | Guest frame matched | 6 / 6 |
| Faceclaw 38 | Guest frame matched | Guest frame matched | 9 / 9 |
| Faceclaw 39 | Guest frame matched | Guest frame matched | 9 / 9 |
| Glassly-derived | Guest frame matched | Guest frame matched | 9 / 9 |

Each uses modeled touch and UART replies and a functional cadence change. Board and controller settings differ by profile and entry path, so these results are not an identical-conditions performance comparison. The recorded frame is the last available at a paused observation after the display wait; the counts show it was not proven to be the first completed frame. Capturing the first guest frame at the actual completion boundary and remaining negative controls are still required for P07. Results do not demonstrate unstimulated boot, physical firmware compatibility or physical recovery. Verified duplicate inputs and deterministic fill files from six new runs were removed; reports and canonical inputs remain.
