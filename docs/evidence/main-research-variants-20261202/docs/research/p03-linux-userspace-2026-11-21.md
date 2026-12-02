# Linux user-space compatibility check

A fresh clone of local review commit `5e05ee711ad57f92319b05f2bec0ef92205743da` ran inside a Debian Bookworm Linux ARM64 container with Python 3.11 and the host OrbStack Docker socket on macOS. The `environment` command returned ready, all ten environment diagnostic tests passed, and `probe-main` reached a one-second sampled virtual boot-reset limit with no main-reset hit. The report is retained; the temporary clone, input copies and dedicated test container image were removed. [Evidence](../data/p03-linux-userspace-2026-11-21.json).

This covers Linux user space inside an OrbStack VM on a Mac. It does not establish a separate native Linux host, Windows, AMD64, a complete boot or frame, or a published clean checkout. P03 remains unverified.
