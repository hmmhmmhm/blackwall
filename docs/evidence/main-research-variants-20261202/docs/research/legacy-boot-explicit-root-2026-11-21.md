# Legacy boot tools: explicit asset roots

The legacy virtual boot and recovery analysis tools now require an explicit `--private-root` pointing to their existing local asset directory. They do not select a default Blackwall home. Historical command examples that predate this change must supply this option when rerun. The expected input files and pinned image requirements remain specific to each tool.

The updated entry points check selected input paths against the supplied root, including resolved symbolic links, and reject output paths that resolve into a Git worktree. Docker bind mounts use the common mount formatter so paths containing commas can be represented correctly. Recovery capture still requires the optional Unicorn dependency when actually run.

On 2026-11-21, the boot test selection passed 31 tests; the generic test selection passed 158 tests; same-board, full-main restore scope, and restored-boot input selections passed 4, 3, and 7 tests respectively. These are software tests, not evidence of a hardware operation or a complete recovery run. No physical glasses were modified.

Independent review found that the two legacy audit tools validate their input directories but do not consistently reject child-file symbolic links that resolve outside the supplied root. This remains open; do not treat those tools as a complete path-isolation boundary. A full recovery execution and Docker mount behavior on an actual comma-containing path have not been revalidated in this change.
