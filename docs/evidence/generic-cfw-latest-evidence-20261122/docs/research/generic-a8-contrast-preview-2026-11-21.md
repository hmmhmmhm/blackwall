# Generic A8 contrast preview

> Historical research record. Statements about current behavior, test results and browser observations describe the original experiment and have not been revalidated here. Original captures and screenshots are not included in this snapshot.

The captured Faceclaw A8 frame has a maximum byte value of 7, so lossless display as 8-bit grayscale is very dark. Generic workbench reports now retain the original buffer and its lossless `screen.png`, and additionally generate a separate contrast preview when the peak is between 1 and 254. Each preview byte is `raw * 255 // peak`; an all-zero or already full-range frame receives no adjusted image. This is a visualization of an A8 buffer, not a measurement of physical display luminance. Existing capture and guest-memory hash checks run before preview generation and the raw buffer is rehashed before use.

The report opens with the adjusted preview and offers `View raw`; the image's accessible label and button title identify the active mode. A Chrome 157 desktop task window displayed a legible preview of the retained Faceclaw frame. The toggle was clicked and the resulting raw image label and `View adjusted` control were observed. The preview screenshot remains private; this was not a physical display or mobile browser test.

The generic workbench suite passed 42 tests, including exact raw and adjusted PNG checks and preservation of source bytes. `node --check web/report/report.js` passed. The browser session and loopback server were stopped and their temporary report was removed; the source capture and screenshot remain.
