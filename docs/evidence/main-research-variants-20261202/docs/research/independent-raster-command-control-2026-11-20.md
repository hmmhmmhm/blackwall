# Independent raster command control

A retained stock 2.4 ARM-generated 42-word glyph command list was extracted from a diagnostic memory capture and rendered with an independent host-side software raster. The resulting 2,048-byte output exactly matched the saved guest framebuffer, including 38 nonzero bytes. There were no unmapped source reads and one draw was processed. The command record and original captures remain private; [the compact result](../data/independent-raster-command-control-2026-11-20.json) records their hashes.

The source command came from a synthetic function-call harness, not a natural boot or a complete dashboard. This single match does not establish coverage of other drawing commands or physical GPU behavior. The offline rendering did not write to guest memory and is not a replacement for the guest framebuffer validation path.
