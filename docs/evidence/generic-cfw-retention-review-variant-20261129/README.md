# Local generic probe source variant

These files preserve an uncommitted source, test, CLI and documentation variant
found in a local retention review worktree on 2026-11-29. Each file is
byte-identical to the local version at the time it was copied. The original
worktree and a private same-volume content copy remain available.

This is a partial historical source set, not the active implementation or a
complete runnable checkout. It does not include every dependency, associated
capture, or the worktree's other uncommitted files. The source and tests have not
been executed as this evidence set. Retention does not establish physical-device
behavior or validate claims associated with another source version.

The two retained board variants use the existing IMU fixture placeholder. Each
was compared byte-for-byte with the corresponding board in the main review tree
after substituting its fixture field; no other differences were found. These
variants do not contain a complete IMU feature fixture and are not ready to run
without the matching input and the rest of their dependencies.
