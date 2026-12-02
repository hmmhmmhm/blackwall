# MSPI0 stock retention fixture comparison

The preceding run stopped at `0x400602b0`, MSPI0 CQFLAGS, reported by a guard whose name is `guard_iom7_tail`. The stock board assigns this bounded retention read to `0x4e92dc`; the Faceclaw-based board assigns `0x4dbf08`. A diagnostic run changed only that board property to the existing stock value after the previous vendor startup fixture adjustment.

The original stock image passed the prior boundary and later stopped at `0x47ff0000` from `0x44e16e`, the bus synchronization read in the existing CPU sleep model. The virtual controller had processed 59 commands; no display capture was obtained. The unchanged Faceclaw-PC run is the comparison that stopped at MSPI0. These observations use an experimental signature-based model and a synthetic memory profile; they do not validate physical hardware or arbitrary images.

[Evidence](../data/mspi0-stock-fixture-2026-11-21.json) includes model hashes and retained logs. [Cleanup](../data/mspi0-stock-fixture-cleanup-2026-11-21.json) records verified duplicate inputs removed and restoration paths. Further investigation must check the sleep fixture's complete preconditions rather than returning an assumed value.
