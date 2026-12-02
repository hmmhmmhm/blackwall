# First modeled frames across the fixed matrix

The opt-in generic touch scenario recorded the first completed and first nonuniform modeled display frames for stock 2.4, Faceclaw 38, Faceclaw 39 and Glassly-derived main images. Each was exercised from direct main reset and from stock 2.4 bootloader reset; the previously recorded Faceclaw 39 boot run was reused. Each boot case observed boot reset before main reset. Both retained first-frame buffers matched separate guest-memory reads at their modeled completion events, and each dashboard displayed the first nonuniform frame.

| Main image | Main reset | Stock 2.4 boot reset | First nonuniform completion |
| --- | --- | --- | --- |
| Stock 2.4 | Matched | Matched | Third in both runs |
| Faceclaw 38 | Matched | Matched | Third in both runs |
| Faceclaw 39 | Matched | Matched | Third in both runs |
| Glassly-derived | Matched | Matched | Third in both runs |

In every run the first completed buffer was all zero, and each of the first three modeled completion batches contained one packing submission. Exact firmware, model, scenario, report and frame hashes are in [the matrix evidence](../data/generic-first-frame-four-image-matrix-2026-11-21.json). The scenario supplies virtual GPIO touch and UART replies and changes functional CPU cadence. Board and controller selections vary by entry and firmware. Results are not physical timing, unstimulated startup, or physical compatibility evidence, and observer noninterference remains a separate question. These observations contribute to P07 but do not independently satisfy its dependencies and remaining criteria.

After each new run, verified duplicate image and deterministic fill files were removed; captures, reports and canonical inputs remain. The evidence records measured disk availability before and after cleanup.
