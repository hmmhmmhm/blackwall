# Local anchor and IMU preflight tools

These files preserve two local tools and their tests. The boot anchor tool compares byte windows; the IMU preflight scans an input for a pinned digest. `manifest.json` lists original repository-relative paths and SHA-256 digests. The files are byte-exact snapshots, not replacements for top-level code in this review checkout.

On 2026-11-29, the full local working tree passed three tests in `test_boot_anchor_audit.py` and three in `test_imu_loader_preflight.py` using Python unittest discovery with bytecode generation disabled. The tests used synthetic data or CLI help; no emulator or physical device was run. The snapshots were compared with those local source files, but their other dependencies and independent execution from this directory were not verified. Results do not establish firmware compatibility.
