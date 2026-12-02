# Latest clean local review candidate

Local review commit `30ce0a4` adds the current experimental RTC/controller combinations, input diagnostics and capture cleanup to earlier local review commit `5deb4ef`. It is not published; public main remained `0f6c94f` when checked. The separate review checkout preserves the other checkout and its unrelated untracked file. A limited scan of its 27 changed files found no firmware/binary files, personal home paths, MAC addresses, private-key headers or common GitHub token patterns. A `/tmp/example-capture` match is a fixed synthetic test path. This limited scan is not a complete publication audit.

A fresh local clone ran the explicitly stimulated Faceclaw 39 boot-to-screen scenario with RTC and controller models. Boot reset preceded main reset; the model recorded one RTC commit and one local-version response, zero collected unsupported accesses, and a first detailed frame matching its separate guest-memory read after the 30-second startup target. The current review checkout passed 111 related tests. Original inputs and reports remain; duplicate generated inputs and fills were removed. [Evidence](../data/p03-latest-clean-review-2026-11-21.json).

This is a clean **local** clone running on macOS and host Docker, not a public-checkout reproduction, native Linux, Windows, or physical hardware result. P03 remains unverified.
