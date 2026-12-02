# Local review candidate: derived main board

The local candidate `be72a7f837f51930b7fba8e15331ab63d7c9f5ba` has public base `0f6c94fbbb7681b48faecfa8566e692f874e8dd4` as its sole parent. The earlier candidate remains intact. No repository or package was published.

The candidate derives the main board from the existing public board with checked input and output hashes. It does not add `models/stock24-main/board.repl`, including in its candidate commit history. The already-public base board and its unresolved embedded-data provenance remain unchanged. See [fixture provenance](p03-encoded-fixture-provenance-2026-11-21.md) and [board derivation validation](stock-main-board-dedup-2026-11-21.md).

A total of 204 tests passed across seven suites. A basic pattern scan of 472 changed files found no matching private keys, common token formats, local home paths, MAC addresses, or NUL bytes. This is not a comprehensive privacy or licensing audit. The earlier matching-code real virtual run verified the derived board's first frame; this candidate was not independently run on hardware.

The project license and external publication remain separate decisions. Evidence: [machine-readable record](../data/p03-dedup-review-candidate-2026-11-21.json).
