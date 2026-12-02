# Alternate bootloader against the stock 2.4 virtual fixture

A boot image extracted from the retained research bundle matched the previously recorded stock 2.3.2.14 boot SHA-256. The static `check-boot` comparison found that the stock 2.4 fixture's 32-byte marker-consumer window differed, and no identical 32-byte window appeared in the alternate boot image. This is a limited static comparison and reports compatibility as unknown.

In a separate virtual run with the stock 2.4 board fixture and Faceclaw 39 main, the alternate boot reset was observed, but main reset was not. The model stopped on a read of `0x7fe000` at PC `0x42e572`, while its reviewed stock 2.4 marker-consumer assumption is at `0x42e582`. The CLI returned a failure and the dashboard reported the recorded read and stop PC. No guard, branch or input was bypassed. [Evidence](../data/generic-boot23-mismatch-2026-11-21.json).

This demonstrates an unsupported fixture/boot combination, not that the released boot and main firmware are incompatible on physical hardware. The original research bundle, canonical firmware and reports remain. Verified duplicate extracts, input copies and deterministic fill files were removed; the evidence records free space before and after cleanup.
