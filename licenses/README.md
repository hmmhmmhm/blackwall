# Upstream licenses

This directory retains licenses and related notices for upstream projects used or consulted. See [NOTICE](../NOTICE.md) for sources and scope.

- `renode.txt` — Renode
- `MIT.txt` — Renode infrastructure MIT permission text referenced by retained source headers, including the Timer14 adapter
- `g2-bootloader-patch.txt` — G2 bootloader patch
- `tdk-invensense-edmp-memmap.txt` — TDK InvenSense eDMP memory map
- `think-silicon-nema-headers.txt` — Think Silicon Nema headers
- `tdk-invensense-bsd3.txt` — TDK InvenSense upstream repository BSD 3-Clause license
- `faceclaw-gpl-3.0.txt` — Faceclaw GPL-3.0 license at the pinned source revision
- `g2flash-gpl-3.0.txt` — g2flash GPL-3.0 license at the pinned source revision

These upstream texts do not select a license for Blackwall's own code or establish which upstream code is included in any particular distribution.

The pinned Debian Bookworm runtime image includes notices for `libicu72`, `libstdc++6`, `zlib1g`, and `ca-certificates` at `/usr/share/doc/<package>/copyright`; the bundled Renode notices are at `/opt/renode/licenses` inside the image.
