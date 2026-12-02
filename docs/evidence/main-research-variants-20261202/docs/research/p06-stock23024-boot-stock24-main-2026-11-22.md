# Stock 2.3.0.24 boot with stock 2.4 main: guarded model boundary

The retained stock 2.3.0.24 package supplied an unmodified boot image with SHA-256 `52ed1c4d043f278f9011d2f2e6555b668ef2ff1e312695f5c28fa7986523b75b`. The main image was the retained stock 2.4 image. This boot differs from the separately reviewed stock 2.3.2.14 boot used by the earlier cross-version test. Current preflight marked its boot marker consumer `disabled-unreviewed` and compatibility `unknown`.

On the shared experimental board, boot reset was observed but main reset was not. The virtual model stopped at PC `0x42e56e` on a guarded read of `0x7fe000`; the dashboard reported `model-fault`, no screen and no pass. CPU fault registers were zero. [Observation, context and report hash](../data/p06-stock23024-boot-stock24-main-2026-11-22.json).

This is an unsupported model boundary for the supplied boot image, not evidence that the two versions are incompatible on physical glasses or that the guest rejected the main image. No marker behavior was invented and no branch was forced. The temporary boot image was verified by hash and removed after capture cleanup; it can be extracted again from the retained stock 2.3.0.24 package. Cleanup reported 7,614,464 additional free bytes, potentially including concurrent activity. Original packages, observations and report remain. No physical device was accessed.
