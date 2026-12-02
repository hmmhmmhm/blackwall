# Virtual touch frame comparison

The offline run report includes a touch comparison panel. When the capture contains verified observed-frame history and a virtual touch event was accepted, the report selects the nearest recorded frame strictly before and strictly after the event's raw tick. A frame at the same tick is excluded. If multiple frames share a timestamp, recorded sequence breaks the tie.

The report shows both 576 × 288 virtual grayscale frames, their raw ticks and sequence numbers, a difference mask, and the changed-pixel count. Frame history is used only after the existing report checks its capture integrity, dimensions, and artifact hashes.

The panel can switch frame previews to the existing contrast-adjusted versions. The same maximum observed raw sample is used to scale every frame, so the preview makes dim frames easier to inspect without changing their relative intensities. The pixel count and difference mask always use unadjusted raw frame values.

Virtual touch acceptance means the emulator admitted the input at its modeled boundary. It does not prove that firmware handled it. Frames near an accepted event show time co-occurrence; they do not prove the event caused a display change.

If either strict pre/post side is missing, the report does not label an automatic comparison as an input effect. Use **Touch compare → Manual two-frame comparison** to select two of up to three verified frames already shown in the report. Their pairwise difference masks and changed-pixel counts are generated with the report, so the comparison works from a local `file://` URL without reading pixels through browser canvas security. The report compares at most three frame choices. If fewer than two verified frames exist, the panel accepts two raw grayscale frame files, each exactly 165,888 bytes. Optional tick labels are informational. The manual comparison does not establish ordering, firmware handling, or causation.

The comparator uses local frame images and difference masks. The report template also references the existing `model-viewer` CDN module, so the complete report is not guaranteed to work without network access. The comparison feature does not upload frame data.

## Verification and limits

An existing private `detailed-boot-normal-bw600-01` capture was rendered using
its saved audit; its three retained frame hashes were checked by the report
builder. This did not rerun the firmware or regenerate that audit. A separate
attempt to re-audit the related `bw601` capture stopped because a historical
private SRAM-fill input was missing. No passing current re-audit is claimed.

Python tests cover changed-pixel counts, strict raw-tick selection, equal-tick exclusion, sequence tie-breaking, missing sides, and the three-frame comparison cap. The report UI was also opened from a loopback server in Safari using a temporary review copy with its remote `model-viewer` script reference removed. The touch tab, three frame choices, raw-tick labels, pair selection, changed-pixel count, and three loaded 576 × 288 images were observed.

The generated report itself was not opened with a `file://` URL because the approved Safari helper accepts only HTTP and HTTPS navigation. Its temporary review copy was not byte-for-byte identical: the CDN import was removed to avoid a network request. The helper's minimized-window screenshot was blank, so the page was checked through its DOM and loaded-image dimensions rather than a visual screenshot. Full visual screenshot verification remains incomplete.

After verification, the temporary private reports, loopback copies, screenshot, and Safari task scripts were removed. This removed 100 files totaling 28,614,309 logical bytes; physical space recovered on APFS was not measured. The original private capture was left untouched.
