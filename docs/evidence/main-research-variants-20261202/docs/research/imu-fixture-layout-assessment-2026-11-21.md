# IMU fixture extraction boundary

The 375-byte fixture captured in guest SRAM was searched as a complete byte sequence in the retained stock 2.4, Faceclaw 38, Faceclaw 39 and Glassly main images. None contained it as one contiguous raw slice. In the stock image, a unique 64-byte slice at feature offset `0xf0` matches image offset `0x382c6d`, but extrapolating that offset backwards to a 375-byte raw window yields 242 differing bytes. [Evidence](../data/imu-fixture-layout-assessment-2026-11-21.json).

The existing loader research identifies a guest SRAM pointer and the 375-byte write request; the prior single-byte virtual mutation independently demonstrated that the matching image fragment reaches the IMU transfer. These observations do not establish how all remaining bytes are initialized or exclude compressed, transformed or noncontiguous storage. Consequently, a generic direct-file-offset extractor would be an unsupported guess. A safe future automatic path needs independently validated identification of the guest buffer and its capture boundary, along with failure controls and trace-provenance checks.

This assessment performed static reads only; no firmware, captured SRAM or physical hardware was modified. The loader document's previous statement that the fixture was absent from Git was corrected to reflect the existing public board model and unresolved provenance.
