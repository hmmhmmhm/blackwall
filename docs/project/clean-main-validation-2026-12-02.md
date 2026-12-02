# Clean main validation, 2026-12-02

## Scope

A fresh public checkout of main commit `5c6ccca382e439966f3150a5af8e95bb977c5fab` was tested on macOS ARM64 with OrbStack and Python 3.14. The Docker image matched the pinned image ID. The original boot and main firmware were supplied separately from a private local source and matched the profile hashes; they are not included in the repository. No physical device was connected.

## Results

| Check | Result | Boundary |
| --- | --- | --- |
| `blackwall assets --profile stock`, `blackwall scenarios` | Passed | Command and profile discovery only. |
| `blackwall environment` | Passed after starting OrbStack | Pinned Renode container started and its version was checked. |
| `blackwall setup` and `blackwall doctor` | Passed | A new, isolated volume used the matching private stock 2.4 inputs. |
| `blackwall report --scenario normal` | Passed | Execution and 30 semantic checks passed; an HTML report was generated. |
| `blackwall report --scenario unknown-boot-marker` | Passed | Execution and 29 semantic checks passed; an HTML report was generated. |
| Selected Python unit tests | 66 passed | The selected CLI, prerequisites, packaging, documentation, setup, and progress tests ran after the fixes below. This was not the complete test suite. |

Initial system-Python tests failed because Unicorn was not installed. A separate Python environment was created using the locally available Unicorn 2.1.4 and Capstone 5.0.9 wheels; both were checked against the project's pinned hashes. Initially, documentation checks also failed on preserved evidence snapshots whose links still referred to their original locations. The active-documentation checks now exclude the contents of the evidence archive and continue to check its index. Historical snapshot links are not validated by these tests.

The two generated reports and their inputs are private local artifacts. Their presence is not a license to publish firmware or copies of the reports.
After the runs, the isolated test volume was removed after confirming that no
containers referenced it. The space recovered was not measured.

## Acceptance evidence

The prior scope-v3 16/16 assessment is historical. The evidence checker found 11/16 when run with this machine's existing private evidence root and 0/16 when pointed at an empty private root. These are results of checking recorded evidence in different environments; neither number measures current emulator accuracy or proves that all scenarios were rerun. The new stock report checks above do not, by themselves, establish all 16 criteria.

Faceclaw, other firmware versions, other host operating systems, long-running stability, and physical-device behavior were not validated in this pass. The absence of the private evidence required by a criterion does not prove the historical experiment failed.
