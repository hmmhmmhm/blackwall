# Faceclaw main-reset capture audit

## Goal and scope

Make the existing pinned Faceclaw 38 main-reset workflow independently re-auditable without changing its virtual board, claiming original bootloader execution, or implying physical-device validation. Treat all firmware, memory, logs, and screenshots as private. A successful audit checks internal consistency against pinned project inputs; it is not cryptographic proof of who created a capture.

## Evidence levels

Historical captures can establish only the facts they retained: the pinned model components, native touch record and guards, raw framebuffer, and matching stopped SRAM. They lack complete launcher and initial-input provenance. Report missing provenance explicitly and do not present them as a fully verified new execution.

A versioned new capture additionally records the pinned launcher and image identity, initial firmware and fill inputs, execution return status, and the frame source evidence actually available from the same execution. Keep private evidence separate from any summary, and never imply that a summary or screenshot is automatically safe to share.

## Interface and validation

Retain the existing execution interface. Add an explicit saved-capture audit path with clear errors and bounded output; do not overwrite the capture. Reuse existing project auditing conventions where they apply. Validate model and input pins, the native touch record against its export, the complete expected guard set and fault fields, and raw framebuffer bytes against the relevant stopped SRAM. Check launcher and status only when the new schema actually records them. Reject missing or contradictory required evidence, including altered frames, callers, guard lists, logs, model inputs, and unsafe output paths. Do not infer unrecorded fault history or framebuffer provenance.

## Verification

First audit a retained historical capture and test meaningful independent mutations. Then perform a fresh pinned main-reset run and re-audit its saved evidence, including negative cases and regression tests for the existing CLI. Keep all captured assets outside Git. Document exact claims and limitations in English.
