# Invalid reset-hit count control

A synthetic observation with boolean `main_reset_hits: true` was incorrectly accepted as a valid reset hit because Python treats booleans as integers. Main and boot hit counts now require nonnegative integers, and a zero-hit `not-observed` result requires an integer zero dropped-event count. Boolean and negative counts are unavailable rather than observed. PC and reset values also require exact integers.

The generic suite passed 127 tests. Replacing the hit count in an in-memory copy of a retained virtual run with `true` now makes the entry requirement fail and the dashboard remain unpassed. Eight retained P02 runs retained their execution classifications. The source captures were not changed; no new firmware execution or physical access occurred.
