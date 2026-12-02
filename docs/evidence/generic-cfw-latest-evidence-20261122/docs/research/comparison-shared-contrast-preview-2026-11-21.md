# Shared contrast preview for first-frame comparison

> Historical research record. Statements about current behavior, test results and browser observations describe the original experiment and have not been revalidated here. Original captures and screenshots are not included in this snapshot.

The comparison report now produces separate display-only previews for low-range A8 frames. Both use the same peak from the two frames and the same `value * 255 // pair_peak` transform. The caption records the pair peak and links to the original lossless PNG. The binary difference image, pixel counts, hashes and expectation are computed from the original frame bytes. All-zero or full-range pairs use raw images without a preview. Pair-relative scaling can differ across separate comparisons and does not represent physical luminance.

Ten comparator tests passed, including a pair with different peaks that verifies one common scale, unchanged raw PNGs and unchanged raw pixel-difference count. Reprocessing retained Faceclaw control and modified candidate captures gave the existing 5,147-pixel difference with a common peak of 7. A Chrome desktop task window displayed the three images; after the caption update, browser observation confirmed the pair-peak label and both raw links. A screenshot of the preceding caption version was retained privately. This did not rerun firmware or test a physical display or mobile browser.

The task browser and loopback server were stopped and the temporary comparison directory was removed. Original captures remain unchanged. P08 remains incomplete and depends on earlier gates.
