# Explicit RTC profile for cold-boot experiments

The previously recorded RTC stop PC `0x4e87e8` matches `str r6, [r0]` in the exact Faceclaw 39 main image. Existing static RTC analysis identifies the same address as a candidate counter-low store. The PC and observed RTC access corroborate that boundary but do not establish why the firmware set the time or prove physical behavior.

The experimental stock24 cold-boot fixture now accepts the existing explicit `--rtc-profile independent-weekday` option; its default remains unchanged, as do the boot-image, board and controller guards. The profile keeps the modeled RTC's value and write-order checks. Preflight records the selection and resulting board hash. This is an experimental virtual combination.

In a 20-second startup target with virtual touch and modeled UART responses, original boot reset and Faceclaw main reset were observed and the first nonuniform frame matched a separate guest memory read. That execution did not establish an RTC counter commit. In a separate 30-second startup-target run with the same explicit profile, the RTC recorded one completed commit and no RTC error, but a later unsupported read at `0x40010410` stopped the model at about 21.8166 virtual seconds before touch or the requested 30 seconds. No screen success is claimed for that run. Both private reports, logs and dashboards remain; duplicate firmware copies and reproducible fill files were removed after verification.

The explicit option passed the preflight regression, which failed before the change, and 81 relevant tests passed. [Execution and hash evidence](../data/coldboot-rtc-profile-2026-11-21.json). Existing P02 and P04 evidence references an earlier source hash and requires regression review before being credited against the modified code.

## Subsequent GPIO boundary comparison

The stopped PC `0x549fce` and the `0x40010410` read match the previously documented Faceclaw 38 write-ready boundary in [the application HCI contract](../hardware/communication/application-hci-ready-contract.md). In this new Faceclaw 39 run the recorded controller peer was in `Complete` / `application-idle-no-rx`, with chip select reported low and ready level unavailable. This is a correspondence with an existing modeled controller boundary, not proof that the new run's pending command or pin level matches the older capture. Do not fabricate a ready value; inspect the exact Faceclaw 39 instruction, controller transaction and configuration before extending that model.
