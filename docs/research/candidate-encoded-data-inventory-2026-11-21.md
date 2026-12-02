# Historical candidate encoded-data inventory

A historical [inventory](../data/candidate-encoded-data-inventory-2026-11-21.json)
reports a bounded scan of the 492 text files changed between local candidate
`39e65b3296b4a41adf679408e05357fa9b2ee92c` and base
`0f6c94fbbb7681b48faecfa8566e692f874e8dd4`. It looked for hexadecimal strings
of at least 128 characters, C-style hexadecimal byte arrays of at least 32
elements, and base64-like strings of at least 256 characters. It recorded six
C-style arrays in the candidate's shared-board delta: three 32-byte patterns and
three 32-byte masks. The 492-file count and all three pattern hashes were
rechecked against the retained local Git candidate. The base is identified by a
local remote-tracking ref; its current remote state was not checked.

A separate historical [comparison](../data/candidate-signature-origin-audit-2026-11-21.json)
reports that each pattern matched a contiguous 32-byte window in a local stock
2.4 main image. It reports no exact match for those patterns in three selected
custom images or for the masks in any of the four images. A [local recheck](../data/candidate-signature-local-recheck-2026-11-29.json)
searched four selected simulator main images and reproduced all 24 recorded
pattern and mask results. The recheck records input hashes, but the identity of
those inputs relative to the original comparison is not established. The
evidence records hashes and offsets, not the pattern bytes. A match does not establish authorship,
license, legal status, or physical-device provenance.

The review branch excludes the candidate delta and other source whose distribution
basis is unresolved. A subsequent local screen of 232 new named Git blobs found
no full occurrence of these three patterns in five tested forms: raw bytes,
contiguous hexadecimal, escaped bytes, simple hexadecimal arrays, or base64.
This screen does not cover partial patterns, other encodings, or the existing
base history. The inventory and comparison are bounded evidence, not a complete
privacy, provenance, or redistribution audit.

A later [bounded window screen](../data/candidate-encoded-window-screen-2026-11-29.json)
examined 1,026 distinct 32-byte windows from encoded data in 243 new blobs
against four selected local simulator images. It found no exact window match.
The screen used the stated encodings, stride, and entropy filter; it does not
cover all possible byte representations or establish redistribution rights.
