# Renode environment smoke check

`blackwall environment` now checks both container execution and the Renode executable's version output. A missing executable, failed command, or unexpected version output is reported as `renode-unavailable`, rather than ready. The check uses the selected immutable image, no network, and does not run firmware.

On the current macOS ARM64 host with a Linux ARM64 Docker engine, the pinned image returned `Renode v1.17.0`; 12 diagnostic tests passed, including failure controls. [Evidence](../data/environment-renode-smoke-2026-11-21.json). This does not establish firmware execution, independent host coverage, or a published clean-checkout reproduction.
