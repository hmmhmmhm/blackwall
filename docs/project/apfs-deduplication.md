# Deduplicating private run inputs on APFS

Historical run directories can contain many copies of the same inputs and dashboard assets. Their paths can be referenced by audit records and HTML reports. Removing a copy can break those records even if matching bytes exist elsewhere.

`tools/deduplicate_apfs_clones.py` can replace selected exact duplicates with independent APFS copy-on-write clones. It does not add firmware or private run data to Git. Each path and its contents remain available, and changing one clone does not change another. Mode and modification time are preserved; file creation time can change. Files with hard links, extended attributes, ACLs, file flags, different owners, or changing content are skipped. This is a local storage optimization, not a backup.

## Usage

Run from a trusted checkout on macOS with an APFS volume. Select only exact basenames that belong to the intended workspace:

```sh
python3 tools/deduplicate_apfs_clones.py scan \
  "$HOME/Library/Application Support/Blackwall/simulator" \
  "$HOME/Library/Application Support/Blackwall/work/private-clone-plan.json" \
  --name sram-fill.bin --name main.bin
```

The scan reads files, checks SHA-256 and metadata, and writes a new private plan. It does not modify the input files. The plan contains local paths; keep it and its journal outside Git. Review its scope and ensure no other task is modifying those files before applying:

```sh
python3 tools/deduplicate_apfs_clones.py apply \
  "$HOME/Library/Application Support/Blackwall/work/private-clone-plan.json"
```

Apply checks both files again, verifies the temporary clone, and atomically replaces the target. Changed or missing files are skipped. Running the same plan again does not replace already processed files. The reported allocated size before replacement is not a measurement of reclaimed physical space; APFS may already share blocks and filesystem snapshots may retain old blocks.

## Recovery and source boundaries

No file is intentionally removed from its original path, so existing reports need no path repair. If a source or clone is lost or corrupted, recover from an independent backup or rerun the original experiment with its pinned inputs. A clone is not an independent backup of its source's disk blocks.

The public tool and project sources can be obtained with `git clone https://github.com/hmmhmmhm/blackwall.git`. The pinned Renode image can be retrieved with:

```sh
docker pull --platform linux/arm64 ghcr.io/hmmhmmhm/blackwall-renode@sha256:4f5f20c390e8c0d2b6336cdb708023cd2110e98ebaed9ae59f995bc057cbc0f8
```

For the stock profile, `blackwall setup` regenerates missing uniform memory
fills, and `blackwall assets --profile stock` shows their expected hashes. A
missing 3,670,016-byte SRAM fill can also be recreated at a new path with the
following command, which refuses to overwrite an existing file:

```sh
python3 - /path/to/new/sram-fill.bin <<'PY'
import hashlib
import sys
data = b'\xa5' * 3670016
assert hashlib.sha256(data).hexdigest() == '392ed4b29e6313b1f531663893b348dd68e9fa5a56f989505236a0bca186c8fd'
with open(sys.argv[1], 'xb') as output:
    output.write(data)
PY
```

The stock firmware and private run captures are not distributed by this
repository; retain licensed copies or their authorized source separately. No
verified public recovery source has been established for them or the board GLB
models. Do not upload those files without verifying redistribution rights.
