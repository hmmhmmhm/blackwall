# Responsive frame comparison report

Frame comparison reports now include a mobile viewport, responsive image grid, bounded images and wrapped diagnostic text. In a task-owned Safari window, the generated report was measured in a 375-pixel iframe: document width was 375 pixels, all three images loaded at 343 pixels wide, and diagnostic text fit within 343 pixels. At 1,440 pixels, the document width was 1,440 and the three images occupied separate grid columns. The task window and local server were closed after the check.

The frame comparison, CLI and workbench suites passed 44 tests. [Evidence](../data/frame-comparison-responsive-2026-11-21.json). These are macOS Safari DOM layout measurements in simulated viewports, not a physical mobile-device or screenshot-based visual review.
