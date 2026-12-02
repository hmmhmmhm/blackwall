# Independent local candidate checkout

The startup identity and cleanup failure changes were integrated into the isolated local review branch as commit `bb28e5b408ac34c795486b46f012b15160628c86`, following `52d307b`. Nine selected source, test and research files were added to the candidate; no change was pushed.

A disposable `git clone --no-local` of that local candidate used its own object store without Git alternates. It checked out the exact commit and passed 57 generic probe, 54 workbench, 13 execution-lifetime and 6 package CLI tests. The temporary checkout was automatically removed. [The manifest](../data/p03-independent-local-candidate-2026-11-22.json) records the candidate, public base, 506 changed paths and hashes for changed files present in the candidate. This is a comparison of Git trees, not a complete sensitivity, license, or distribution audit.

This verifies independent local Git object availability, not fetching the unpublished commit from GitHub. The fixture distribution question and full candidate review remain unresolved. Public checkout, uncached registry access and independent host coverage have not been established by this check. The historical local candidate and the main worktree are preserved. No physical hardware was accessed.
