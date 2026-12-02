# First-frame mutation comparison with exact virtual input time

The earlier baseline and candidate were reconstructed from the retained Faceclaw 38 reference and assembler fixture; both reconstructed hashes match the prior recorded inputs. They have identical appended code and differ only in a four-byte call at `0x4c494e`. Both ran from the same stock 2.4 boot fixture using the explicit RTC, controller, shared-IOM and precise virtual touch scenario.

Both boot and main resets were observed, and both timers and touch inputs recorded exactly `30,000,000,000` virtual ticks. Their first nonuniform frames each matched separate same-event guest reads. The comparator found matching recorded model and scenario settings, packet bytes and input time; 5,147 of 165,888 pixels differed. The expected-different assertion passed, and an expected-equal negative assertion failed as intended. [Evidence](../data/precise-visible-mutation-2026-11-21.json).

This supersedes the earlier **incomparable** result for this newly executed pair; the older result remains preserved. No PC hook verified the changed call in these specific runs, although execution of the same mutation was observed in an earlier bounded experiment. Equal recorded settings and input times do not prove identical internal state or physical compatibility. This is partial P08 evidence, not completion of its dependencies.

Reconstruction used the retained `visible-mutation-inputs-20261121-01/fixture.s` and `fixture.ld`, LLVM 21 `clang`, `ld.lld`, and `llvm-objcopy`; the input hashes above verify reproduction. Original firmware, captured frames, reports and assembler sources remain; duplicate runtime images and fills were removed after hash checks.
