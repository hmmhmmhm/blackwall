# Review virtual frame evidence

Render a retained frame-scenario capture with:

```sh
python3 blackwall frame-report --capture CAPTURE --output OUTPUT
```

The capture must contain the expected manifest, witness and exported frame evidence. The renderer checks recorded entry observations and frame data as applicable before creating a new output directory outside the repository. It does not verify every runtime or model hash. It does not run an emulator or connect to hardware.

`tools/frame_comparison.py` provides a Python `compare(left, right, output, expected=None)` function for two retained captures. It reports differences in declared run conditions and frame pixels. Matching conditions and pixels do not prove instruction-identical execution, general firmware compatibility, or physical-device behavior.

Captures and reports can contain firmware-derived data or local paths. Review their contents and redistribution basis before sharing them. The included tests use synthetic data.
