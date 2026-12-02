# Synthetic virtual-memory fill review

A [bounded local inventory](../data/synthetic-memory-fill-review-2026-11-29.json)
checked 162 previously pending files with the names `sram-fill.bin` and
`itcm-fill.bin`. All 81 files of each name were uniform `0xA5` data, with the
same size and SHA-256 within each group. These files initialize a virtual memory
model; they are not complete guest-memory captures.

The review found 160 files named by a `probe.resc` in the same directory. The
two remaining files had no colocated probe script. Existing project cleanup
and recovery workflows impose additional checks, including input identity,
process state, and references. All reviewed files remain in place because a
matching fill pattern alone does not establish that deleting an input is safe.
The inventory covers only the named, previously pending files and does not
establish the state of other captures or any physical device.
