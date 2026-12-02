# Faceclaw 39 guest IMU buffer observation

The private read-only observer was attached at the separately identified Faceclaw 39 write-function entry `0x52272e`. During an actual virtual main-reset run it observed one request for the modeled feature destination and captured a bounded 375-byte guest SRAM buffer. Its hash matched the previously observed stock fixture; the first detailed frame matched same-event guest SRAM.

Compared with a retained Faceclaw 39 run without the extra hook, selected stop state, virtual input, CPU/guard observations and first-frame evidence matched. This bounded comparison does not prove instruction-identical execution or absence of all observer effects. [Evidence](../data/imu-guest-buffer-faceclaw39-2026-11-21.json).

The address is known for this version; automatic discovery for unknown firmware is not implemented. A guest write request is not evidence of physical sensor acceptance or EDMP execution. Prototype source and captured buffer remain private. The verified duplicate input/fill files and disposable clone were removed; original firmware and reports remain.
