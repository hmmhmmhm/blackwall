# Historical synthetic boot without handoff

A historical virtual run used a ten-byte synthetic boot image with a reset
vector that branches to itself. The recorded CLI result was exit 1 with a
`main-reset-not-observed` dashboard boundary. It did not report a passing
screen. The [summary](../data/current-no-handoff-control-2026-11-21.json)
includes the synthetic bytes and their SHA-256; they are not a real bootloader.

The retained [report](../data/current-no-handoff-control-report-2026-11-21.json)
was recovered by its recorded SHA-256. Its boot hash and vector agree with the
synthetic bytes, and the encoded Thumb branch loops to itself. The report
records one boot reset, no main reset, no dropped entry events, and zero display
captures. Its main input and runtime hashes also match the summary. The CLI exit
and dashboard boundary are historical summary claims; this review did not
independently rerun the CLI or verify the dashboard.

This negative control does not establish a physical-device behavior, bootloader
compatibility, successful boot, or recovery. The user-supplied main image and
other virtual capture files are not included in this evidence snapshot.
