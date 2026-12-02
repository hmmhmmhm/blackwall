# Compare observer controls

`tools/observer_control_audit.py` compares two virtual-run JSON reports, with and without an entry observer:

```sh
python3 tools/observer_control_audit.py --on ON_REPORT --off OFF_REPORT
```

The result reports whether the declared run inputs match, whether the enabled observer recorded a main reset, and which samples from the disabled run fall within the declared main-image range. Check `conditions_match` before interpreting the runs together.

A sampled PC within the main-image range does not establish an exact reset hit, identical execution paths, or physical behavior. The output includes the selected samples, so review their contents and the input reports before sharing. The accompanying tests use synthetic reports.
