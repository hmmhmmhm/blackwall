# Historical generic observation validation

This snapshot preserves the local generic probe source, its original test file, and three observation-validation notes from the historical review. These copies are evidence, not an installed or complete generic-probe implementation. The full test file also covers other components that are not included in this snapshot.

To exercise only the self-contained classification controls with synthetic inputs, from the repository root run:

```sh
PYTHONPATH=docs/evidence/generic-observation-20261122/tests \
  python3 -m unittest test_generic_boot_fix.StopClassificationTests
```

The notes describe historical test results and retained virtual observations; they do not assert that those historical tests or experiments were repeated when this snapshot was retained. The focused test above does not run firmware, an emulator, Docker, or physical hardware. Matching hashes and synthetic classification tests do not establish general firmware compatibility or prove the historical observations.
