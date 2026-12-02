# Shared-board static signature inspection

`blackwall check-shared-board` inspects four selected code patterns used by the experimental shared board. It reports aligned match counts and up to eight addresses per pattern, together with candidate and source hashes. A unique match, a missing match and multiple matches are observations rather than a compatibility decision. Existing exact-PC model branches can bypass the patterns; the inspection does not cover all assumptions, prove that a path executes, validate the bootloader, or establish physical behavior.

The command was run on the existing stock 2.4, Faceclaw 38, Faceclaw 39 and Glassly inputs without running Renode. Each of the four selected patterns had one aligned match in each image; the result explicitly remains `compatibility: unknown`. [Results](../data/shared-board-signature-preflight-2026-11-21.json).

Five focused tests cover missing, ambiguous, odd-address and bounded match reporting, the actual CLI, and equality between catalog patterns and the reconstructed model's byte arrays. The prior five shared-board assembly tests and 103 generic tests also pass. The command does not persist firmware copies. This is partial P05 work; P05 and its prerequisites remain unverified.
