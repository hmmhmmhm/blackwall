# Historical IMU feature observation summary

A local inventory contained 50 files labeled as observed IMU feature data.
Forty-seven have the same content hash as the 375-byte image in the documented
[public release comparison](../hardware/sensors-input/imu-feature-image-release-comparison.md).
Three differ from that content by one byte. The aggregate counts and limitations
are in the [summary data](../data/imu-observed-feature-local-summary-2026-11-29.json).

In all three cases, the report identifies the fixture as `board-default`; its
recorded fixture hash and the retained board's fixture field both match the
public release image. The observed output differs from that input by one byte.
This comparison does not establish when or why the difference arose.

A separate local experiment record describes an intentional one-byte mutation.
Its recorded candidate main hash matches all three reports, and its candidate
fixture hash and difference offset match the observed files. However, neither
of the two report hashes named in that record matches these three reports. The
record is consistent with the observations but does not prove that these are
the same executions or independently establish how the captures were produced.

One current local main image matches the source hash in that mutation record.
Using that image, the recorded offset and the observed one-byte fixture change,
an in-memory reconstruction matched the recorded candidate main hash. No
candidate binary was written or executed. This check depends on locally retained
inputs and does not establish their provenance or future availability.

The three associated local reports record the same input hash, a
`machine-stopped` outcome, an IMU loaded flag of false, and 240 feature bytes
in their diagnostic field. These are recorded virtual-run observations; the runs
were not repeated for this summary. The different diagnostic byte count and the
375-byte exported file describe different recorded fields and are not treated as
an unexplained pass or failure.

The content comparison does not establish how the variants were made, the
capture chain of custody, physical-device behavior, or redistribution rights.
The raw exports and reports remain local for further review.
