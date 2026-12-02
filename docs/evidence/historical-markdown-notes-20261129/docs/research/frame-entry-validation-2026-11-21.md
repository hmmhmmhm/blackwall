# Frame scenario reset context validation

The Faceclaw-family frame scenario already records boot and main reset contexts during the same execution as the frame. Its success validation now checks each observed PC, SP, and VTOR against the supplied image vector and mapped base. It requires positive hit and sequence numbers, boot before main, and exactly one record per expected label. The existing reviewed boot image hash check remains in place.

This closes a validation gap: the previous boot path did not compare the observed boot SP with the boot image vector, and a zero boot sequence could pass its relative-order comparison. The check does not prove an entire boot, validate physical hardware, or generalize the scenario to unreviewed firmware.

The 31-test scenario suite passed. A retained Faceclaw 38 boot-to-frame run passed the new context check against its original input hashes; changing the recorded boot SP in memory made the check fail. This was a re-audit, not a fresh firmware execution. See [evidence](../data/frame-entry-validation-2026-11-21.json).
