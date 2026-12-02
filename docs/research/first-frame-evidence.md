# First-frame evidence helpers

`tools/generic_first_frame.py` instruments the existing virtual display model at known source anchors and validates exported first-frame observations. The helper rejects models whose anchors do not match and checks the recorded completion counts, frame sizes, and equality with the guest-memory bytes exported for the same event.

The reported same-event relationship depends on the instrumentation and export path being trustworthy; matching files alone cannot independently prove when the reads occurred. `has_detail` describes the last captured frame and may be false even when an earlier detailed frame was captured. The included tests use synthetic buffers and check that the current tracked models accept the instrumentation anchors; they do not execute the virtual machine or validate physical hardware.

Exported frames and guest-memory data can contain sensitive or firmware-derived bytes. Review their contents and redistribution basis before sharing them.
