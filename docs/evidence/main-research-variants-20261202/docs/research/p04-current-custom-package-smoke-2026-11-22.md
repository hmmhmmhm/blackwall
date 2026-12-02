# Located Faceclaw 39 and Glassly package smoke tests

Correction: the Faceclaw 39 and Glassly packages described in the earlier audit were found in their retained offline-generation folders after the initial location search missed them. Their package, extracted main and boot hashes match the earlier four-package evidence. The current CLI's package-with-boot preflight reported `executed: false` and compatibility `unknown` for both.

Each extracted main was also run separately from main reset for a one-second virtual smoke test on the shared experimental board. Both satisfied the main-entry requirement, reached the virtual limit with zero reported CPU fault registers, and recorded the expected package and main hashes in their reports. [Structured evidence](../data/p04-current-custom-package-smoke-2026-11-22.json).

These short runs do not establish full boot, display output, physical compatibility, package authenticity, or an independently reproducible upstream build. Package boot components were checked during preflight, not executed in these runs. Duplicate capture inputs were removed after verification; original packages, raw inputs, reports and observations remain. Cleanup reported 7,749,632 and 7,815,168 additional free bytes respectively, potentially including concurrent activity. No physical hardware was accessed. P04 still depends on P03 and full claim review.
