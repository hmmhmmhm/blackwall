# P02 revalidation after shared-board report integration

The generic runner changed to attach the static shared-board inspection to its input report. The previous runner is retained in the local candidate checkout documented in [the local reproduction](../research/p03-shared-board-clean-checkout-2026-11-21.md). Comparing the runner sources shows only the explicit `shared-experimental` inspection and source/payload hash check were added; observer setup, collection and failure classification were unchanged.

The six existing board/entry combinations and the observer-on/off eight-second comparison were rerun with the current runner. All reached their sampled virtual limits without collected faults; both longer runs recorded the pre-handoff UART marker and the enabled run observed main reset. The disabled run does not directly establish main reset. [Run results](../data/p02-shared-report-regression-2026-11-21.json).

The 103 current generic tests passed. The prior [real pre-start failure, model stop, and local host-process timeout controls](../data/p02-current-failure-controls-2026-11-21.json) remain tied to their preceding runner version; their relevant collection and classification source is unchanged. The timeout was not a Docker timeout. These results do not establish full boot, instruction-identical paths or physical behavior.
