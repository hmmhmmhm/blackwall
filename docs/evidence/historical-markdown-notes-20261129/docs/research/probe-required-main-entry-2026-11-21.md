# Required main entry for automated probes

`probe-main --require-main-entry` keeps the report and dashboard but returns exit 1 if the main reset and its PC/SP/VTOR context were not verified. With a boot image it also requires a matching observed boot reset and boot-before-main order. The option cannot be combined with preflight or a disabled entry observer. Exit 0 establishes this entry requirement, not a complete boot or screen.

In fresh virtual runs, an intentional looping synthetic boot without main handoff returned 1 and retained its dashboard. A Faceclaw 39 direct-main run observed reset and returned 0. The 18 workbench tests passed, including context/order failure controls. [Evidence and cleanup](../data/probe-required-main-entry-2026-11-21.json). No physical hardware was used.
