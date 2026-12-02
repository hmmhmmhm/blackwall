# Paused IMU fault diagnostics

A read-only post-pause prototype recorded the IMU model's last write and patch counters on the isolated single-byte negative control. The failure report recorded `7c160001`, zero of 375 feature bytes, 25 dispatcher bytes and four key bytes. The previous run without this diagnostic and the prototype agreed on virtual stop ticks, stop reason, sampled PC and IOM4 access. This bounded comparison does not prove instruction-identical execution or that the last observed write caused the fault.

The runtime now captures these modeled values after pausing, with an explicit unavailable result if the model is absent. The workbench displays valid values only alongside an IOM4 model fault and labels them observations. The generic suite passed 125 tests. The prototype's report and runtime remain; the disposable clone and verified duplicate input files were removed. [Evidence](../data/imu-fault-snapshot-prototype-2026-11-21.json). No physical hardware was accessed.
