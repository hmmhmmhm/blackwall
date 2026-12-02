# IMU feature fixture: single-byte virtual control

Using the same stock 2.4 main image, shared model, runtime, reset mode, virtual duration and touch scripts as the retained passing first-screen run, an isolated virtual run changed the first expected feature byte from `01` to `00`. All other board bytes and the strict model matched; the two text board files differ by one byte. The original source model was not edited.

The original recorded first detailed frame after the 30-second stimulus. The altered-fixture run reached main reset but stopped at 7.9177 virtual seconds on an IOM4 peer write at `0x40054120`, sampled PC `0x58236c`, with no first detailed frame. The strict IMU model explicitly compares guest transfer bytes against its configured fixture. This negative control demonstrates that this modeled boot-to-screen path depends on the configured byte validation; it does not prove physical hardware needs those bytes or determine their distribution rights. It is a direct-main virtual run, not a ROM or bootloader boot. [Structured evidence](../data/imu-feature-single-byte-control-2026-11-21.json).

The baseline and new reports, modified board, logs and dashboards remain. The verified duplicate main image and deterministic fills were removed through `blackwall clean-capture`; the original image remains. No physical hardware was accessed.
