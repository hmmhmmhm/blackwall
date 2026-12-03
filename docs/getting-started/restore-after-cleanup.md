# Restore a Blackwall workspace

Clone the public repository and follow the [contributor test guide](../project/testing.md) to download the pinned Python wheels and run the default tests. Pull the pinned Renode image as shown in the [quickstart](emulator-report-quickstart.md). The Python unit suite can run without firmware; optional native and retained-capture tests have additional prerequisites and may be skipped.

## Restore the stock 2.4 inputs

The stock 2.4 EVENOTA bundle was available from the vendor CDN on 2026-12-03. Its SHA-256 matched the previously retained bundle. The vendor may remove or change this URL. Firmware is not included in this repository; keep the downloaded bundle and extracted inputs private.

From the repository root, choose a new private directory outside the checkout:

```sh
umask 077
private_dir=/path/to/new-private-directory
mkdir -m 700 "$private_dir"
curl --fail --location 'https://cdn.evenreal.co/firmware/a0d486afe862a9121657477b98667c95.bin' \
  --output "$private_dir/stock24.evenota"
python3 - "$private_dir" <<'PY'
import hashlib
from pathlib import Path
import sys

sys.path.insert(0, 'tools')
from blackwall_package import parse_bundle

root = Path(sys.argv[1])
bundle = (root / 'stock24.evenota').read_bytes()
expected_bundle = '363198f8d543a5c1181d8a213e9077285cb865700a1885c8dc7c1b9324fd0e05'
if hashlib.sha256(bundle).hexdigest() != expected_bundle:
    raise SystemExit('Stock bundle hash mismatch')
components = {entry.name: entry.payload for entry in parse_bundle(bundle)}
inputs = {
    'boot.bin': (components['ota/s200_bootloader.bin'], 'ecb91896234392e2b98ec80b1ac3ebf4aa27726d3cbed10927edf0b44d83d665'),
    'main.bin': (components['ota/s200_firmware_ota.bin'][32:], 'df8cfddf3bd29a8351129a8364a8e0dafb347ffc7bfcbca5b52fdd973a7cce4a'),
}
for name, (data, expected) in inputs.items():
    if hashlib.sha256(data).hexdigest() != expected:
        raise SystemExit(f'{name} hash mismatch')
for name, (data, _) in inputs.items():
    with (root / name).open('xb') as output:
        output.write(data)
PY
python3 blackwall setup --source . --profile stock --volume blackwall-stock \
  --boot-image "$private_dir/boot.bin" --main-image "$private_dir/main.bin"
python3 blackwall doctor --volume blackwall-stock
```

Use an owner-only directory and a restrictive umask such as `umask 077`. This recreates the pinned stock inputs, not a physical device backup. No device connection or firmware installation is required.

## Limits

Previous private Renode captures and independent audit artifacts are not published. Re-running a scenario can create new evidence but cannot guarantee the exact original captures or timings. Faceclaw and other research variants have separate pinned inputs and are not restored by the stock procedure above. If those inputs or retained captures are unavailable, their optional tests and historical re-audits cannot be reproduced from this repository alone.
