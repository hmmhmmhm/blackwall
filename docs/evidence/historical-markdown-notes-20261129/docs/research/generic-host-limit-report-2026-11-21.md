# Host-limit negative control and reporting

A real virtual run used the stock 2.4 boot image and Faceclaw 39 main with a one-second host observation limit and a 120-second virtual target. The boot reset was observed; the main reset was not. At 0.3822675 virtual seconds the runtime reported `host-limit`; the CLI returned exit 2 and the dashboard classified the result as `virtual-limit-not-reached`, without a screen or a pass. This is a runtime observation limit, not a forced Docker process timeout.

The workbench now explains the configured host limit, requested virtual duration and observed virtual duration in microseconds when this boundary occurs. A new regression test failed before the change and passed afterward. The actual retained failure was rendered into a separate dashboard and checked for the three values; 82 related tests passed. [Evidence](../data/generic-host-limit-report-2026-11-21.json).

The test modifies no hardware. The original input, failure report and dashboard remain; source-verified duplicate inputs and deterministic fills were removed. This negative case is partial P09 evidence and does not complete its dependencies.
