# Instrumented no-frame control

The retained Faceclaw 38 / stock 2.4 boot failure was reprocessed as a bounded first-frame negative control. Its retained `strict.cs` hash matches the report and contains both first-packed and first-detailed capture hooks. The run stopped on a model fault before main reset, with zero display captures, no first-frame record or frame/guest files, and no screen image. The current workbench correctly reports a failed `model-fault` boundary and no screen. [Evidence](../data/p07-instrumented-no-frame-control-2026-11-21.json).

This was a previously executed virtual run, not a new guest execution. It confirms that this particular pre-main failure did not produce a stale or fabricated frame with instrumentation present. It does not test a running main that never activates the display, prove capture instrumentation noninterference, or complete the P07 negative-control requirement by itself.
