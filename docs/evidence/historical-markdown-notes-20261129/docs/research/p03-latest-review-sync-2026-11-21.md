# Local review checkout and fresh clone

A separate local review checkout was updated with the recent generic probe, reset-context validation, frame requirement and environment diagnostic changes, then committed as `d1e8200`. The review checkout passed 72 generic, 31 frame-experiment and 12 environment tests. A fresh local clone of that commit then ran a Faceclaw 39 direct-main probe with `--require-main-entry`, observed the reset context and exited successfully. The fresh clone and verified duplicate inputs were removed; the report and canonical inputs remain. [Evidence](../data/p03-latest-review-sync-2026-11-21.json).

The commit is local and unpublished, and the fresh clone is not an independent public checkout. The run did not require a frame. Native Windows and separate native Linux hosts have not been tested. These results do not complete P03 or establish physical device compatibility.
