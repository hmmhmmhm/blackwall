# Clean local clone after package input fix

The local review branch was independently cloned at commit `396527d551c58fbea4eef29a1df2d4cf5ba704ac`; its HEAD and initially clean status were checked. The clone passed 81 input, package and extraction tests, including the FIFO and oversized-package controls.

From the clone, the retained stock 2.4 package was run with its boot image, shared experimental board, a 30-second virtual limit, precise virtual touch/UART stimulus and `--require-frame`. Boot reset preceded main reset; the first detailed modeled frame matched same-event guest SRAM, with SHA-256 `81200ab102c507de6a5853a33086958d16bcb93168ff631ee76b6c8c391adba2`. Execution stopped at 30.605 virtual seconds. Report SHA-256: `d54ab77b710373f2f18672166eb51a03a9fbb85260e8cac35269019742f3a23b`.

The temporary clone was removed; the retained input package, report and frame remain. Four verified reproducible capture copies were removed; `clean-capture` recorded 7,766,016 additional free bytes, potentially affected by concurrent activity. This was a local clone on macOS ARM64 with a cached container and explicit virtual stimulus. It is not a public checkout, physical-device result, or proof of natural boot; P03 remains open.
