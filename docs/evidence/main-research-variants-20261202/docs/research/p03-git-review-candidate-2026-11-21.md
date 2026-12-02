# Isolated Git review candidate

A detached worktree at the public base commit `0f6c94fbbb7681b48faecfa8566e692f874e8dd4` was populated from the verified local fallback archive (`0035961a110aa0de4dfd2136f30f67f77bb06242b402e8402f411efbbc7232b9`). It additionally includes the two pinned upstream GPL texts, their notice and index updates, and five local research records. The 2,142 archive files outside the explicit overlay matched the source manifest; all archive and overlay paths are present in the isolated Git index. The original working tree was not staged or modified by this operation.

The isolated index contains 469 changed files and has Git tree `d612ebf3c5a4511707a094a4f5b86f3e64a598e5`. There are no unstaged tracked changes in that worktree. The current 155 generic tests and 11 board-anchor tests passed there; `git diff --cached --check` passed. The runtime files match the earlier independently executed fallback archive, but that execution was not a public checkout or a new run of this Git index.

The worktree and staged changes remain local under the simulator directory; no commit or publication was made. This is a concrete review candidate, not a complete release audit. The distribution basis of firmware-derived data, project license, comprehensive provenance/privacy review, public checkout and host coverage remain open. P03 remains unverified.
