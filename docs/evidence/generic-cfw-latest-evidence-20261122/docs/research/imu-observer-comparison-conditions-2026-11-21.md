# IMU observer settings in comparisons

Exploratory report and first-frame comparisons now include the complete recorded IMU observer configuration in their model-condition check. An observer being absent on only one side, a different selected PC, a different observer source hash, or malformed recorded observer metadata prevents a same-condition claim. Legacy reports with the observer absent on both sides remain comparable under the existing rules.

In two real retained captures, stock and Faceclaw 38 had identical first-frame bytes but different observer PCs; the comparator returned `incomparable` rather than passing an equality expectation. Faceclaw 38 and Glassly had the same recorded observer and scenario settings and passed the equal-frame comparison. [Evidence](../data/imu-observer-comparison-conditions-2026-11-21.json). The current generic suite passed 139 tests. Matched observer metadata does not prove identical execution or noninterference.

The runner change is limited to report comparison and a module import; removing that change in memory exactly reconstructs the prior P02 runner hash. Removing the added comparison test likewise reconstructs the prior test hash. Firmware execution and existing P02 entry observations were not altered by this comparison-only change.
