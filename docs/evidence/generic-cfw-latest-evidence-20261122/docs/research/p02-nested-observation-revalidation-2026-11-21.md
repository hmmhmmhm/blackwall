# Observer evidence revalidation after nested observation checks

The source change since local candidate `be72a7f` adds object-type checks for three observation fields; the test change adds nine malformed-input controls. The 123-test generic suite passed.

All eight retained P02 matrix reports matched their previously recorded hashes. Their original observation files matched the observations saved in each report and the updated collector classified all eight as execution-observed at the virtual limit. This reuses prior virtual runs; no new ARM execution occurred. The prior observer-on/off limitations and historical runtime hashes remain unchanged. Details: [evidence](../data/p02-nested-observation-revalidation-2026-11-21.json).
