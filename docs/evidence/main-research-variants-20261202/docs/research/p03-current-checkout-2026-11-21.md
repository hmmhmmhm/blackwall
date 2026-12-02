# Current local review checkout

Local candidate commit `f7be2203cd747814b13aabeb582855edacdf4487` includes the recovery, board-selection, primary-error and upstream MIT-reference changes. A new local clone passed 116 generic tests. On macOS ARM64 with Docker, the shared experimental fixture ran a stock 2.4 boot and Faceclaw 39 main through observed boot and main reset to the stimulated 30-second first frame. The first detailed frame matched the same-event guest memory. [Evidence](../data/p03-current-checkout-2026-11-21.json).

A bounded scan of 543 objects reachable beyond the public base, including 478 blobs, found no binary blobs, exact matches to the five checked firmware hashes, or matches to the checked personal-identifier and credential patterns. This is not an exhaustive security, firmware-fragment or license review. The project owner has not yet selected a license for Blackwall's own code.

Verified duplicate inputs and fill files were removed; the clean temporary checkout was removed after confirming its commit and clean state. The candidate repository, original inputs and report remain local. The free-space difference for temporary-checkout removal was measured separately and may include concurrent system changes. The candidate has not been published; P03 still needs an actual public-checkout verification and its remaining review.
