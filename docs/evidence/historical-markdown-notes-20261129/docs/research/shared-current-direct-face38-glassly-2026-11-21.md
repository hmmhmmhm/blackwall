# Current shared-board direct-main screen checks

Faceclaw 38 and Glassly raw main images were run independently from main reset on the current shared experimental board. Each reached the exact 30-second virtual input point, accepted the synthetic touch and UART response scenario, and produced a first detailed 576 × 288 frame matching a same-event guest-memory capture. Each observed main reset, reached the virtual limit, and recorded no CPU fault or unhandled access. [Evidence](../data/shared-current-direct-face38-glassly-2026-11-21.json).

The two first detailed frames have the same hash under these recorded conditions; this is an observation, not proof that the firmware is functionally identical. The scenario changes modeled functional cadence and uses synthetic inputs. It is not an unstimulated boot, bootloader-reset experiment, or physical-device validation. Prior direct-main results for stock 2.4 and Faceclaw 39 used the same shared-board direction but predate the latest report-recovery changes; they remain separately versioned evidence.

Each capture's duplicate main and deterministic fill files were removed with the guarded cleanup after report and dashboard generation. Original images, observations, screens and cleanup records remain. This adds bounded P07 evidence; P07 and its prerequisites remain unverified.
