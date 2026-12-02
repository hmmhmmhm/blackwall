# Stock display anchor exact-match scan

The existing `blackwall frame` command already provides separate, version-bounded stimulus-driven scenarios for stock 2.4 and the Faceclaw family. The generic `probe-main` path does not yet execute those scenarios. These paths and their prior results should not be conflated.

For each of the four stock observation PCs, the 32-byte stock window was searched across the complete Faceclaw 38, Faceclaw 39, and Glassly main images. Three windows have no exact hit in any candidate. The GPU post-store window has one hit per candidate, at `0x530056`. See [hashes and complete results](../data/generic-display-anchor-scan-2026-11-21.json).

A matching byte window is only a relocation candidate. It does not prove instruction boundaries, runtime reachability, the role of the code, or safe observation at the candidate address. No hooks or firmware modifications were applied by this scan. Generic activation needs independent semantic and dynamic validation or an observer based on a verified device event, while preserving the existing pinned scenarios as controls.
