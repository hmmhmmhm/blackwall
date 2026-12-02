# Preserve primary failures alongside frame errors

If execution had already failed and a captured screen was malformed or missing, the collector kept the original error in JSON but replaced the raised diagnostic detail with the later frame error. The frame validation error is now recorded separately while the original failure remains the primary diagnostic. If there was no prior error, an invalid or missing frame still causes failure.

Focused tests reproduced both masking cases before the fix, checked the two resulting error fields and exception, and checked the frame-only failure. The generic suite passed 116 tests. [P02 source-scope comparison](../data/p02-frame-error-scope-check-2026-11-21.json) verifies the actual runner edit and retains the prior execution and observer evidence under its original runtime hashes. The simultaneous error cases here are controlled tests, not a newly observed physical or virtual firmware failure.
