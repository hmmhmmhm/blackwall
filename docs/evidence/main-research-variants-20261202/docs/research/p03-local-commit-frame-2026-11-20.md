# Local commit checkout frame reproduction

A fresh local clone of review commit `5e05ee711ad57f92319b05f2bec0ef92205743da` recreated the [appended-code candidate](appended-code-return-frame-2026-11-20.md) and ran its boot-to-frame command using supplied inputs. The run observed boot reset, main reset, appended code and its lower-address return in order. The 576×288 frame matched a captured guest SRAM slice and its recorded hash. The temporary checkout and generated candidate were removed after the run; the report and capture remain. [Evidence](../data/p03-local-commit-frame-2026-11-20.json).

This is a local commit, not a published checkout. It ran on macOS ARM64 using a cached container and modeled touch/UART responses. It does not establish native AMD64 or Windows support, arbitrary firmware compatibility, or physical behavior. P03 remains unverified.
