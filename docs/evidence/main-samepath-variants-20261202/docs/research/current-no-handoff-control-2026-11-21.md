# Current CLI: boot without handoff

A ten-byte synthetic virtual boot image loops at its reset vector and cannot hand off to the supplied Faceclaw39 main. The current CLI ran it on the stock24 virtual board for one requested second with `--require-main-entry`. It recorded one boot reset, zero main resets and zero dropped events. The command returned exit 1; the dashboard reports `main-reset-not-observed`, did not pass and shows no screen. [Evidence](../data/current-no-handoff-control-2026-11-21.json).

The report, dashboard and runtime remain. The synthetic source and verified capture input copies and fill files were removed; the synthetic bytes and hash in the evidence reproduce the input. This tests a synthetic negative control, not an actual bootloader, physical compatibility or recovery.
