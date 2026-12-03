# Historical local worktree drafts

These patches preserve tracked, uncommitted drafts found during the 2026-12-03 cleanup. They are historical evidence, not patches to apply to current main. The relevant private-root API and contributor test guide were subsequently committed and updated; the untracked earlier test guide exactly matches the version in commit `b2de21b`. Generated dashboard and task-log lines in the drafts do not supersede current records. Firmware, raw captures, and machine-specific private paths are excluded.

`original-main-11-commits.patch.gz` contains the 11 local commits that were ahead of the old checkout’s recorded remote reference. Author email headers were removed. It is a text patch archive, not firmware or raw captures. The old checkout also contained additional modified and untracked files, some unavailable locally; this archive does not claim to preserve those files.

`old-checkout-selected-documents.tar.gz` preserves 5 additional text documents and 78 sanitized historical JSON summaries found in the old checkout. Potential secrets, memory or payload fields, long data, and identifying paths were excluded or redacted. These are lossy summaries and do not replace original captures, firmware, or a complete checkout.

`old-checkout-sanitized-test-logs.tar.gz` contains 21 additional historical text test logs with potentially sensitive lines and paths redacted. The logs are incomplete historical records, not executable tests or raw captures.

`private-capture-summary.json.gz` contains allowlisted scalar results extracted from 4207 of 5000 bounded local audit/report JSON files (scan status: bounded). Paths are relative, and raw payloads, memory, firmware, identifiers, and free text are omitted. It cannot reconstruct or independently authenticate the original captures.

`retention-record-summary.json.gz` contains allowlisted scalar facts from 32 of 586 bounded retention reports (scan status: completed). It omits paths outside the archive, free text, private material, and raw captures; it is not a full backup.

`cold-test-selected-scripts.tar.gz` contains 1594 distinct historical test, audit, observer, or model source files selected from a compressed local test archive. Known private-path, credential, and large embedded-data patterns were excluded. These files are historical evidence, not a verified runnable workspace; the original raw captures and firmware are not included.
