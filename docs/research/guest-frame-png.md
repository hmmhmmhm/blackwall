# Guest A8 frame PNG conversion

The [frame conversion helper](../../tools/frame_a8.py) encodes a 576 × 288 guest A8 byte buffer as an 8-bit grayscale PNG. It accepts a row-major `bytes` buffer, preserves every input byte as a grayscale sample, and rejects other types or lengths. It requires only the Python standard library.

The PNG represents the supplied buffer values; it does not establish that the buffer came from a physical display or that grayscale values match the optical output of a device.

Run the synthetic tests without a firmware image or hardware:

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -p test_frame_a8.py -v
```
