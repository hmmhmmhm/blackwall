# Board anchor input integrity

The board anchor audit now rechecks both complete source and extracted payload hashes after reopening each input, using bounded regular-file reads. Previously, changed bytes between vector inspection and comparison could be associated with stale reported hashes. A changed source prefix is rejected even if the raw payload is unchanged.

Five board audit tests passed, including source-prefix and payload mutation controls. A real static audit of the Faceclaw 38 reference against Faceclaw 39 completed with input hashes bound to the compared bytes. Its configured PC windows matched at the same offsets; this does not prove ABI or boot compatibility. [Evidence](../data/board-anchor-input-integrity-2026-11-21.json). No firmware was executed or sent to hardware.
