# Shared experimental board

The `shared-experimental` board is an opt-in virtual fixture. Its current MSPI1 clock-domain revision was tested with stock 2.3 and 2.4, Faceclaw 38 and 39, and one Glassly image. Stock 2.3 was tested with both the stock 2.3 and 2.4 virtual boot fixtures; this is not a physical compatibility claim. The board is reconstructed from the frozen stock model and a hash-checked delta, with a separately checked clock-domain correction. The original components remain unchanged. Model code and board hashes are recorded in each report.

Before an exploratory run, inspect four selected instruction signatures without starting the emulator:

```sh
python3 blackwall check-shared-board --main-image /path/to/main.bin
```

The JSON reports missing, uniquely aligned, or ambiguous matches and their addresses. When the retention store and return sites each match uniquely, it also decodes the preceding Thumb BL and compares its target with the modeled function entry. The command exits successfully when inspection succeeds, including when signatures are missing or the target differs. It always reports compatibility as unknown. Some retention branches use fixed PCs. [Signature examples](../data/shared-board-signature-preflight-2026-11-21.json), [call-target examples](../data/shared-board-retention-call-preflight-2026-11-21.json).

For a main-side 32-bit OTA marker read, the model requires the startup or setter instruction signature, the marker address, and the corresponding CPU register value. The runtime matches the instruction window at the executing PC. It does not enforce image-wide uniqueness or prove that the three setter windows belong to one function. The separate boot marker fixture uses the reviewed boot image and its configured PC.

To run a 30-second virtual scenario and require a guest-memory-verified frame, provide the main and boot images and an output directory outside the repository:

```sh
python3 blackwall probe-main \
  --board shared-experimental \
  --main-image /path/to/main.bin \
  --boot-image /path/to/boot.bin \
  --output /path/to/new-output-directory \
  --virtual-seconds 30 --wall-seconds 120 \
  --device-touch-screen --precise-input-start --require-frame
```

Omit `--boot-image` to start from main reset. Stock 2.4, Faceclaw 38, Faceclaw 39, and Glassly each reached a guest-memory-verified first detailed frame under both entry modes with the signature-only main marker model. The boot-reset runs used the reviewed stock 2.4 boot image. `--preflight` checks image vectors and assembles the model without starting Renode. Select this board explicitly. This board includes its own synthetic device fixtures and cannot be combined with the separate shared-IOM, stock-cold-boot, RTC, controller, or reference-board modifiers.

The boot fixture and synthetic controller, power, memory, and display behaviors are bounded assumptions. Successful execution does not establish compatibility with arbitrary images, physical hardware, complete boot or safe installation. The relocated instruction signatures include guest-code reads whose observer effects remain unverified. Keep source firmware outside Git. See [the shared-board experiment](../research/retention-cross-family-screen-2026-11-21.md) and [CLI run evidence](../data/shared-board-cli-reproducibility-2026-11-21.json).

When a boot image is supplied, the report identifies exact matches to the reviewed stock 2.4, stock 2.3.2.14, or stock 2.3.0.24 boot image and selects the corresponding marker-read address. Other hashes are marked `unreviewed-image`. All of these reports retain `compatibility: unknown`. [Boot 2.3 virtual run](../research/boot23-shared-cli-2026-11-21.md), [stock 2.3.0.24 marker](../research/p05-stock23024-exact-boot-marker-2026-11-22.md).
