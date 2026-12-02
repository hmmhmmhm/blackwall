# Public Renode image check — 2026-11-20

An anonymous Docker manifest inspection with a fresh temporary Docker config succeeded for the documented GHCR manifest digest `sha256:4f5f20c390e8c0d2b6336cdb708023cd2110e98ebaed9ae59f995bc057cbc0f8`. Its config digest was `sha256:e840c2b9a83dbf9be060047839aaaf6d434e7d4c52635191319afc14f4217649`, matching the locally inspected image ID. Six layers were reported. The local image reports Linux ARM64. The check confirms anonymous manifest access, not a clean pull or execution on another host or architecture.

Storage pressure interrupted the check: the data volume had 108 MiB available. We removed 59 duplicate main/boot and A5 initialization files only from 16 runs created during this work, after verifying firmware hashes against retained source images and verifying fill contents; logs, generated reports, frame captures, and canonical inputs remain. This recovered approximately 120 MiB. The simulator directory still occupies approximately 38 GiB and the volume remains nearly full. No old or unverified artifacts were removed.

P03 remains incomplete: independent pull/run, host coverage, model provenance, and clean-checkout verification require further evidence.

## Public-source rebuild audit

The Dockerfile now downloads the official Renode 1.17.0 ARM64 archive by URL with its pinned SHA-256, so it no longer requires a local archive in the build context. A macOS ARM64 build completed; `/opt/renode` regular-file hashes matched the published image, and the rebuilt image executed a bounded one-second direct-main virtual smoke. The rebuilt image ID differed from the published pinned ID and is rejected by the normal runner; use the documented pinned pull for normal execution. Matching the Renode file tree does not prove whole-container equivalence or byte-identical reconstruction. [Evidence](../data/renode-public-rebuild-audit-2026-11-20.json).
