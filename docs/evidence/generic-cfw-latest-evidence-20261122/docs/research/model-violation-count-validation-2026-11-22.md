# Validate model violation counts before classification

The memory-policy and system-control violation counts were previously interpreted by truthiness. Malformed values such as `"0"` could be classified as a modeled hardware fault and hide a concurrent CPU fault. Present counts must now be nonnegative integers, excluding booleans; malformed observations are classified `observation-invalid`. Existing host failure precedence and support for historical records that omit the fields remain.

Tests reproduced the former behavior and cover malformed values, zero and positive counts, collector rejection, missing fields and host-error precedence. The generic host selection passed 179 tests. Retained normal and intentional UDF observations retained their prior classifications. Independent source review found that the current runtime emits these values as integers and identified no regression. These are host checks of retained observations, not a new guest or physical-device run.
