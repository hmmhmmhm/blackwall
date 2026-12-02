# Generic boot and main reset observation

The generic boot-reset runner now observes the supplied bootloader reset as well as the main reset. It records PC, SP, vector-table address, hit count and observer sequence for each. Boot context is compared against the supplied boot image vectors; a complete boot-to-frame report also requires boot entry before main entry. A main-reset observation alone is not promoted to a boot-reset observation. Direct-main runs retain their separate entry mode.

In a virtual stock 2.4 bootloader / Faceclaw 39 main pairing, the observer captured boot PC `0x432cb2`, SP `0x2007fb00`, VTOR `0x410000`, then main PC `0x601a3e`, SP `0x2007fb00`, VTOR `0x438000`, without dropped observer events. No frame was captured. The pairing is virtual and does not establish physical compatibility.

The P02 regression repeated six board/entry smokes and an eight-second stock24 observer-on/off pair; all reached their sampled limits without reported faults or unhandled accesses. The enabled observer saw both boot and main reset in order. The disabled run sampled a PC in the main image but did not witness its exact reset; observer noninterference is not established. The generic runner, workbench and observer suites passed 70 tests. [Evidence](../data/generic-dual-entry-observer-2026-11-21.json).
