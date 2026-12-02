# Check the local emulator environment

Run `python3 blackwall environment` to check the Docker engine, the pinned local image, container startup, and the Renode version. The command reports JSON and exits successfully only when those checks pass. It does not load firmware or access a device.

The check starts two containers with networking disabled and without added mounts: one runs `/bin/true`, and the other runs Renode with `--version`. It does not pull an image automatically. A missing pinned image is reported with the documented pull command.

To check another already installed image, provide its full local image ID with `--renode-image sha256:...`. An explicitly selected non-default image is unreviewed, and the check executes programs from that image. Use an image you trust; the check does not impose resource limits. A successful result does not establish firmware behavior or physical compatibility. The automated tests mock Docker responses; they do not verify a live Docker installation.
