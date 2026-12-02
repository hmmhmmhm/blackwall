# Encoded board-fixture provenance review

A historical candidate, `d5f19c2bbc4fa37adec556639e07fffc84e4dadc`, added a
board model with five encoded fields. The [historical comparison record](../data/p03-encoded-fixture-provenance-2026-11-21.json)
reports their sizes and source comparisons without including their bytes. The
five fields were rechecked against `models/stock24/board.repl` at local base
commit `0f6c94fbbb7681b48faecfa8566e692f874e8dd4`: each is byte-identical to
the corresponding base field. The candidate changes 467 paths relative to that
base. The record's references to a public base refer to this local
remote-tracking snapshot; current remote state was not verified.

The 1,888-byte AES fixture is recorded as 32 command/reply pairs with zero
command key fields. The 153-byte GAF fixture matched the repository's published
research-default profile. The historical check found no occurrence of two known
photographed identifiers in the five decoded fields; that limited check does
not establish that other sensitive or device-specific data are absent. A
bounded search did not find complete copies of the longer fields in five checked
main or boot images. It does not rule out derived or protected material.

The 25-byte dispatcher matches a public TDK/InvenSense dispatcher in release
1.1.9. The initial 375-byte feature-image comparison against that release found
similarity but no complete match. A later comparison found exact matches in
TDK/InvenSense releases 1.0.7 and 1.1.2; see the [release comparison](../hardware/sensors-input/imu-feature-image-release-comparison.md)
and `NOTICE.md` for the BSD 3-Clause notice. Byte equality does not establish
the chain of custody of the captured guest data or the firmware's SDK version.

The other encoded fields and any additional embedded data retain unresolved
provenance and redistribution questions. These bounded comparisons do not prove
physical-device behavior or complete the public-reproducibility gate. No new
copy of the encoded fixture bytes is included in this record.
