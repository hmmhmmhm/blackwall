# Selected container diagnostics

`blackwall environment --renode-image sha256:FULL_IMAGE_ID` checks a selected local immutable image and attempts a network-disabled container startup using its reported Linux ARM64 or AMD64 platform. Mutable tags, mismatched image IDs and unsupported platforms are rejected. Non-default images are labelled `explicit-unreviewed`. The command does not check whether Renode exists in the image or execute firmware.

On macOS ARM64, the pinned default image passed the real container startup check. A separately selected local Debian ARM64 image also passed and was reported as unreviewed; a mutable image tag was rejected with exit status 1. AMD64 selection is covered by mocked Docker responses, not by a real AMD64 execution in this check. The environment, generic probe and workbench suites passed 64 tests. This is partial P03 evidence and does not establish a published clean checkout, native AMD64 or Windows support.
