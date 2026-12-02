# IMU fixture chain: first-screen control

A retained stock 2.4 main-reset run on the shared experimental board reached the 30-second virtual input, then captured a first detailed frame matching guest SRAM. An otherwise matched new virtual run disabled the patch dispatcher and feature payload along with eight dependent B2S, WOM, power-save and GAF settings. The main image, runtime and strict model hashes matched; board hashes necessarily differ.

The disabled-chain run observed main reset, then stopped at 7.904 virtual seconds with an IOM4 `peer-write` at `0x40054120` (observed PC `0x58236c`). The planned 30-second input was not attempted and no first detailed frame was captured. The result shows a failure boundary under this combined model change; it does **not** isolate the 375-byte fixture or establish physical behavior. The first attempt removed only three fields and failed before guest execution because WOM requires B2S; it remains recorded. The full field list, report hashes and observations are in [the evidence](../data/imu-fixture-off-screen-2026-11-21.json).

The modified boards exist only in separate virtual capture directories. Both reports and dashboards remain. Verified copies of the stock image and deterministic fill files were removed with guarded cleanup after each run; the canonical image and original captures remain. No hardware was accessed.
