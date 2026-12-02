# APFS cleanup results, 2026-12-02

A private Blackwall simulator workspace was screened for repeated `main.bin`, `sram-fill.bin`, `g2-temple-assembly.glb`, and `g2-temple-board.glb` files. Only regular files with matching SHA-256, supported metadata, and unchanged identities were selected. The [APFS deduplication procedure](apfs-deduplication.md) replaced duplicates with independent copy-on-write clones. The private plan and journal remain outside Git because they contain local paths.

| Basename | Paths retained and verified |
| --- | ---: |
| `main.bin` | 2,050 |
| `sram-fill.bin` | 1,738 |
| `g2-temple-assembly.glb` | 535 |
| `g2-temple-board.glb` | 535 |
| Total | 4,858 |

The total includes a 20-file pilot. After the run, all 4,858 paths were independently read and checked against the planned SHA-256; no mismatch was found. Their saved modification times and distinct source/target inode numbers were also checked. A small independent-write test confirmed APFS copy-on-write behavior. The stock setup and doctor commands passed afterward with separately supplied, hash-matching firmware. The temporary Docker verification volume was removed.

The targets represented about 15.9 GiB of allocated file blocks before replacement. This is not a prediction of physical savings: blocks may already have been shared, and snapshots or other processes can affect filesystem usage. Available space measured immediately before and after the main pass rose from about 10.60 GiB to 14.64 GiB, a net change of about 4.04 GiB. The figures include system-wide activity and cannot attribute every byte to this operation.

The file paths and contents remain in place; creation times may have changed. Clones are not independent backups. Project source and the deduplication tool are available from <https://github.com/hmmhmmhm/blackwall>. The pinned Renode image is documented in the project README. Proprietary firmware, private captures, and the board GLB files were not uploaded. Keep authorized firmware and independent backups; the repository does not establish a public download source or redistribution license for those files.

## Additional passes

Three additional passes used the same checks for memory and storage snapshots,
model code, logs, and reports. They verified 2,526, 7,921, and 385 paths,
respectively, with no hash, saved modification-time, or inode mismatches.
Across all four passes, 15,690 paths in 60 basename categories were preserved
and independently rechecked. Matching content alone was used for grouping;
different firmware or snapshot contents were not merged.

The filesystem reported 10.60 GiB available before the main pass and 27.97 GiB
after the final pass, a net increase of 17.37 GiB over that interval. These
are system-wide observations taken at different times; other activity and APFS
snapshots can affect them. They are not a direct measurement of bytes freed by
individual clones. The earlier 4.04 GiB observation is an intermediate result,
not an additional saving to add to the 17.37 GiB.
