# Bounded Git history screen

On 2026-11-29, a local audit examined objects newly reachable from review commit `748adf8` compared with its ancestor `0f6c94fbbb7681b48faecfa8566e692f874e8dd4`. It read 783 blobs, 596 trees, and 123 commits; no object exceeded the audit's 20 MiB per-object limit.

The audit searched the blobs for four short instruction sequences selected from a retained local preflight source. It checked raw bytes, contiguous lowercase and uppercase hexadecimal, lowercase space-separated hexadecimal, lowercase escaped bytes, and Base64. No matches were found in the checked representations. The sequences are omitted here because their provenance and redistribution terms remain unresolved.

This was a bounded search, not a determination of authorship, licensing, privacy, or fitness for publication. It excludes the ancestor's history, other local refs, untracked files, other sequences, and untested encodings. A local private retention ref still points to an earlier version containing material held for provenance review. No remote publication was performed as part of this audit.
