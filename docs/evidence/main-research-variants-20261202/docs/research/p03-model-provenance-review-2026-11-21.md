# Model and image provenance review

In local review commit `1693db3`, all six components of the stock 2.4 boot profile and all six checked Faceclaw model components match their repository-pinned SHA-256 values. The current local Renode image has the expected image identity and reports Linux ARM64. Its `/opt/renode/licenses` directory contained 346 files at inspection. `NOTICE.md` names the adapted bootloader-package source, Renode, graphics headers and sensor-map notices, and the four referenced notice files are present. The frozen model files retain Renode copyright banners.

These checks establish internal identity and the presence of selected notices, not authorship or complete legal compliance. The dependency license files were counted, not individually audited; origin and redistribution conditions across the entire unpublished range remain to be reviewed. The Dockerfile fixes the base-image and Renode archive digests, but its package installation is not version-locked, and an independent rebuild with identical final image identity has not been demonstrated. Anonymous pinned image availability and blob verification are separately recorded in [the registry check](p03-anonymous-image-2026-11-21.md).

[Evidence](../data/p03-model-provenance-review-2026-11-21.json). P03 remains unverified; no firmware or private backup was uploaded.
