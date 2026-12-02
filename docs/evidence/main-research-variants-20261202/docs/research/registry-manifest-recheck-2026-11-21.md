# Public Renode manifest recheck

An unauthenticated registry client requested a pull token and downloaded the pinned public GHCR manifest. Its bytes matched digest `sha256:4f5f20c390e8c0d2b6336cdb708023cd2110e98ebaed9ae59f995bc057cbc0f8`; the manifest references the expected image configuration `sha256:e840c2b9a83dbf9be060047839aaaf6d434e7d4c52635191319afc14f4217649` and six layers. This check did not download or rehash the layers.

The local `blackwall environment` command started the existing pinned Linux ARM64 image and reported Renode v1.17.0 without executing firmware. README wording was corrected to describe the version check. The pinned image was not removed or replaced, and no firmware or device was accessed. This is not a clean-cache Docker pull, native AMD64/Windows test, or validation of the unpublished generic candidate.
