# Observed timer and frame stages in generic reports

> Historical research record from 2026-11-21. References to current behavior and passing checks describe that experiment, not a new verification of this snapshot. The original capture and browser screenshots are not included here.

The generic workbench now includes the precise input deadline in the timeline only when the scenario was explicitly selected, the timer reports `fired: true`, and its integer virtual tick is within the recorded run. The recorded tick is converted to microseconds by integer division; it is not a physical-device timestamp. Missing, false, boolean or out-of-range ticks do not produce an event.

After first-frame artifacts have passed existing validation, the stage list distinguishes the first packed frame and first detailed frame by their observed event indices. Neither stage receives an invented timestamp. Captured UART scenario packets remain in the separate untimed packet list because the observation does not record individual packet times.

A regenerated dashboard data file from the retained Faceclaw 38 frame run recorded the timer at 30,000,000 µs, packed and detailed frames at event indices 1 and 3 with time unavailable, and six untimed packets. Forty-one workbench tests passed, including invalid timer controls. The check inspected generated dashboard data; it did not perform a browser or physical-device test, or rerun firmware. Temporary dashboards and test logs were removed; the retained capture is unchanged.
