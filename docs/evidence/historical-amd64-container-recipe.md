# Historical AMD64 Renode container recipe

`tools/renode-container-amd64.Dockerfile` is an exact copy of a local experimental recipe. It selects a digest-pinned Debian base and downloads a checksum-pinned Renode 1.17.0 portable archive. The original remains in the local workspace.

This retention review did not download the archive, independently verify the pins, build the image, or run Renode. Docker's build check could not connect to the local Docker daemon. The recipe is therefore retained for further review, not as a verified or supported execution path. Obtaining and distributing upstream components remains subject to their respective terms.
