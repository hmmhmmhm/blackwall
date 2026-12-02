# Firmware image and execution research

This directory contains 16 documents.

[Documentation index](../README.md)

## Documents

- [arm display mutation oracle](arm-display-mutation-oracle.md)
- [firmware candidate registration design](firmware-candidate-registration-design.md)
- [firmware candidate registration](firmware-candidate-registration.md)
- [firmware comparison acceptance](firmware-comparison-acceptance.md)
- [firmware compatibility matrix](firmware-compatibility-matrix.md)
- [firmware simulator proposal](firmware-simulator-proposal.md)
- [generic CFW boot scope and estimate](generic-cfw-boot-scope-plan.md)
- [main display integration frontier](main-display-integration-frontier.md)
- [main read routing pilot](main-read-routing-pilot.md)
- [native candidate semantic contract](native-candidate-semantic-contract.md)
- [native main boot acceptance](native-main-boot-acceptance.md)
- [original main full memory](original-main-full-memory.md)
- [original main system reset](original-main-system-reset.md)
- [pinned main loader](pinned-main-loader.md)
- [raw firmware execution audit](raw-firmware-execution-audit.md)
- [vendor startup sequence](vendor-startup-sequence.md)

- [Shared experimental board](shared-experimental-board.md): reproduce the bounded stock and Faceclaw boot-to-frame scenario with one opt-in fixture.

### Recover an interrupted generic capture

New `probe-main` runs record a `capture-input.json` manifest before starting Renode. If the virtual execution finished but report generation was interrupted, reconstruct a report in a new private directory:

```sh
python3 blackwall recover-main --capture /path/to/capture --output /path/to/recovered-report
```

Recovery verifies the retained input hashes, process journal, stopped owner, and absent Docker container. Docker must be available for the absence check. It reads the saved observation and copies available display evidence; it does not execute firmware again. Earlier captures without the manifest cannot use this command. Package provenance added after execution may be unavailable in a reconstructed report. A reconstructed report remains subject to the original run's failures and evidence limitations.
