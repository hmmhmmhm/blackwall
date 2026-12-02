# Validate display rejection counts before classification

The observation classifier previously treated any truthy `display.rejections` value as a modeled display fault. A malformed string such as `"0"` could therefore mask a valid CPU fault as `model-fault`. The collector and direct classifier now treat a present rejection count as valid only when it is a nonnegative integer; malformed values become `observation-invalid`. Existing host and pre-start failure precedence is retained, as is support for historical observations that omit the field.

Tests reproduced the prior misclassification and now cover string, boolean, negative, fractional and null values, collector behavior, and the valid zero/one cases. The generic host selection passed 176 tests. Reclassifying retained normal and deliberate UDF observations preserved `execution-observed` and `cpu-lockup`. This was host-side validation; no new guest or physical hardware run was performed.

Independent review found no new defect in this change. Adjacent `memory_policy_violations` and `system_control.violations` values remain truthiness-based and require separate input validation; this change does not claim the entire observation schema is validated.
