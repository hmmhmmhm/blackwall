# Four-input entry and frame evidence audit

The fixed matrix retains evidence for both entry paths and a guest-derived frame for each input. On 2026-11-20, the six custom-firmware captures were rechecked using `frame_workbench.verify_entries` and `build_model`: each entry record matched its witness, boot-reset preceded main-reset where applicable, and the frame hash and guest SRAM bytes matched. The stock results below are taken from existing reviewed audit records; they were not independently rerun in this audit.

| Main image | Direct main reset and frame | Stock 2.4 boot reset → main reset and frame | Evidence |
| --- | --- | --- | --- |
| Stock 2.4 | Recorded | Recorded | [Main](../data/stock-main-reset-context-frame-2026-11-20.json), [boot](../data/evenota-stock-boot-frame-2026-11-20.json) |
| Faceclaw 38 | Rechecked | Rechecked | [Direct runs](../data/cfw-main-reset-frame-observer-2026-11-20.json), [boot](../data/faceclaw-evenota-stockboot-frame-2026-11-20.json) |
| Faceclaw 39 | Rechecked | Rechecked | [Direct runs](../data/cfw-main-reset-frame-observer-2026-11-20.json); boot capture `frame-cli-faceclaw39-boot-20261120-01` |
| Glassly-derived | Rechecked | Rechecked | [Direct runs](../data/cfw-main-reset-frame-observer-2026-11-20.json); boot capture `frame-cli-glassly-boot-20261120-01` |

The custom boot captures are retained in the local simulator directory. Each checked custom frame has SHA-256 `5bed2a24ac17aa73a627552376d35af5c27988fd57e60e12faa7c29b55403501`. Identical captured pixels do not establish equivalent firmware behavior. The stock boot capture has a different frame hash and was not run under identical conditions. Scenarios use virtual touch, UART responses and modeled peripherals; boot/main pairing is virtual. These are not unstimulated boots, physical compatibility evidence, or proof of long-term stability.

This audit is partial evidence for P06–P08, not acceptance of those gates: their earlier dependencies, observer-on/off controls, negative cases, same-condition comparisons and other required checks remain outstanding. No points are added by this audit.
