# Emulator tools

This directory contains tools for emulator execution, models, and validation. Browse them by topic below.

The original tool files remain in `tools/` to preserve existing commands, Python imports, and pinned research asset hashes. Subdirectories provide topic indexes.

| Category | Contents | Files |
| --- | --- | ---: |
| [analysis](analysis/README.md) | Code, image, and log analysis | 156 |
| [verification](verification/README.md) | Validation and auditing | 313 |
| [execution](execution/README.md) | Virtual execution and observation | 119 |
| [preparation](preparation/README.md) | Input and model preparation | 28 |
| [renode](renode/README.md) | Renode models and containers | 68 |
| [data](data/README.md) | Research configuration and candidate data | 72 |
| [support](support/README.md) | Common tools and helper scripts | 101 |

See the [project README](../README.md) and [execution guide](../docs/getting-started/emulator-report-quickstart.md) for startup commands.

To export one known command list from a private captured memory snapshot, use `python3 tools/command_list_export.py --snapshot SNAPSHOT --base 0x21000000 --address ADDRESS --words COUNT --output OUTPUT`. The output is a private `NCL0` record containing a little-endian word count followed by the captured words. The exporter checks alignment, bounds and a 4,096-word maximum; it does not identify command lists or establish GPU accuracy.
