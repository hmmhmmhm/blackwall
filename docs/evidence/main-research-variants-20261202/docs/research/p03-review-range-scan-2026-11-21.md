# Review of the unpublished change range

The isolated local review candidate `1693db3` includes the Docker bind-path fix. Compared with public main `0f6c94f` at the time checked, the full unpublished range changes 157 files. A pattern scan of those files found no binary/firmware files, personal home paths, MAC addresses, common GitHub token patterns, or private-key headers. Four temporary-path matches were fixed synthetic test paths or Docker build paths. This is not a complete privacy, license, ownership, or provenance audit.

The review checkout passed 112 related tests. The earlier fresh-clone screen run was on its parent commit; the additional path change was separately verified with a real firmware main-entry run and a Docker marker read. The candidate remains local, and public-checkout, native Linux and Windows reproduction remain unverified. [Evidence](../data/p03-review-range-scan-2026-11-21.json). P03 is not yet complete.
