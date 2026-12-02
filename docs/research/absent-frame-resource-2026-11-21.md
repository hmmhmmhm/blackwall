# Absent-frame report resource handling

> This is a historical local record. The six boot-report tests passed in the
> review checkout on 2026-11-29. The browser checks and retained captures
> described below were not independently repeated for this record.

The report template used to request `screen.png` immediately, even when a failed run contained no screen. The script hid the image afterward, but the browser had already requested a nonexistent file. The template no longer preloads a screen or describes a fabricated dashboard; the existing script assigns the captured image only when screen data exists.

Two retained reports were rebuilt with the current template and inspected using isolated headless Chrome and a temporary loopback server. The model-fault report displayed `NO DISPLAY DATA` and requested neither screen image; the frame-bearing report requested its contrast-adjusted image and the resulting DOM contained that image source. The first browser check incorrectly expected the raw image even though this report defaults to the adjusted image; the corrected check explicitly allowed both supported screen names. No guest execution was repeated. The 43 workbench tests and `git diff --check` passed. Temporary reports and browser profiles were removed by their temporary-directory owner.
