# P05: assumptions beyond PC windows

The previous 22-window comparison covers selected PC anchors, not all peripheral behavior. A source review identified additional assumptions that require family-specific evidence before broad compatibility claims.

| Area | Current source behavior | Evidence still needed |
| --- | --- | --- |
| External NOR retention | `models/generic-main/run.py` attaches retention power unconditionally for profiles using that runtime. The prior comment called this opt-in, but the attachment itself is unconditional. | Determine which firmware and scenarios require it and compare behavior with and without the model; do not infer physical retention. |
| Touch scenario | `models/generic-main/device-touch.py` uses a particular pad, GPIO, UART protocol and clock behavior. | Demonstrate applicability per family and distinguish scenario stimulus from naturally occurring device behavior. |
| RTC and controller | Stock and Faceclaw board descriptions differ in RTC flags and controller settings; the runner also composes and optionally overrides model components. | Validate the actual combination and response contracts per family. Matching source hashes proves integrity, not behavioral compatibility. |
| Startup peripherals | ADC, power, GPIO, clock, IOM and other fixture responses are modeled constants or policies shared substantially across boards. | Establish their provenance and test their effects for each declared profile, including unknown candidates. |

This is a static source inventory. It does not establish that these assumptions are wrong, that a physical device behaves this way, or that every firmware family is compatible. No guest execution or hardware operation was performed for this inventory. The existing runtime and its recorded hash were preserved; the comment discrepancy remains to be resolved alongside the profile behavior.

Follow-up: generic preflight and captured input manifests now declare the configured unconditional MSPI1 retention model and mark hardware verification false. Configuration is not proof that attachment succeeded. This makes the existing assumption visible without changing its behavior. The generic unit selection passed 159 tests, including metadata checks for four boards and both entry modes. This is not an on/off firmware comparison.

An independent source review compared the latest P02 evidence to the revised runner: removing the metadata block restores the previously recorded runner hash, and the generic runtime hash is unchanged. The added JSON field can affect external consumers that enforce an exact schema. Existing guest execution evidence remains bounded to its original configurations; these host tests add no hardware or new guest validation.
