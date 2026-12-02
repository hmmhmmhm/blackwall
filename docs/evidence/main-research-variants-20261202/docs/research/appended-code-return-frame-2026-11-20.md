# Appended code return observation

The frame observer accepts two distinct in-image instruction addresses regardless of address order. Their actual execution order remains a separate recorded property. A repeat of the [appended-code candidate](appended-code-execution-frame-2026-11-20.md) used the same boot and main image hashes with observation points moved to appended address `0x7df048` and return address `0x601a70`.

The virtual observer recorded boot reset, main reset, appended address and return address in that order, each once. The stimulus-driven scenario subsequently captured a guest SRAM-verified 576×288 frame. Address hits are not a complete instruction trace. This is one virtual reference-layout case with modeled touch and UART replies, not physical validation or arbitrary firmware support. [Evidence](../data/appended-code-return-frame-2026-11-20.json). The frame experiment, CLI, and comparison suites passed 46 tests.
