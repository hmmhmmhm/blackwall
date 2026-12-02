# Bind recovered IMU captures to the retained report

When a retained report records a captured IMU feature buffer, recovery now verifies the saved 375-byte export against that report's digest before creating a new report. It checks the digest again during copying. A missing, unsafe, or changed export is rejected. The recovery metadata states whether an original report digest was available; if no digest was recorded, recovery remains possible but cannot claim this comparison.

An existing cleaned stock virtual capture was recovered with its original input supplied. The recovered digest matched the original report and the reconstruction recorded `original-report` as its digest reference. Controlled tests rejected both altered and missing exports and checked the unavailable-reference case; all 16 recovery tests passed. The generic suite passed 136 tests before the final assertions were added, and the recovery suite was rerun afterward.

The retained report and capture are local evidence, not authenticated signatures. Comparing their hashes detects inconsistent files but does not prove either file could not have been modified together. No new firmware execution or physical-device operation occurred.
