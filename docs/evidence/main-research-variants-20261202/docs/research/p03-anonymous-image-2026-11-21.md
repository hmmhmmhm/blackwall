# Anonymous image availability and integrity

Without local credentials, the public registry issued a pull token for the pinned Renode image. The manifest bytes matched the pinned manifest digest and its config digest matched the locally pinned image ID. The config and all six layers were downloaded as streams and each size and SHA-256 matched its manifest entry. The config identifies Linux ARM64. No firmware was included in this registry check. [Evidence](../data/p03-anonymous-image-2026-11-21.json).

This establishes anonymous registry availability and complete blob integrity at the time of the check. It is not a fresh Docker import, a native AMD64 or Windows run, or a published clean-checkout firmware execution; P03 remains unverified.
