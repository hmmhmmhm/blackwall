# Docker bind paths containing commas

Docker parses `--mount` arguments as CSV: an unquoted source containing a comma was rejected before container startup. The generic firmware probe now encodes each mount field as CSV, preserving commas, quotes and spaces. A regression test covers all three; an actual Debian container read a marker from a bind path containing both a comma and a quote. A one-second Faceclaw main-reset run using an output path containing a comma reached main reset and retained its report. This is not a boot-to-screen or native Windows/Linux result.

106 related tests passed, and the four-image input audit and seven negative controls passed. The prior P02 source was recovered from the local review commit and matched its recorded hash; the change is limited to mount encoding and generates byte-identical mount arguments for all eight prior P02 regression paths. Existing P02 execution evidence is therefore reused rather than rerun. [Evidence](../data/docker-path-csv-2026-11-21.json). Other historical tools may still need equivalent fixes if exposed to arbitrary paths.

The original firmware and report were preserved; generated duplicate inputs and fills were removed using the checked cleanup command.
