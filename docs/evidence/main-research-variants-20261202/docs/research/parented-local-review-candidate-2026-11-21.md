# Local candidate with project history

A separate private local candidate commit uses the current project HEAD as its parent and contains the then-current 389 modified or untracked project files. The original project branch and index were not committed or pushed. The candidate has a local validation identity and is for review; it is not an approved publication. Its commit, changed-file hashes and local path are in [the evidence](../data/parented-local-review-candidate-2026-11-21.json).

A new independent checkout of that commit matched the recorded changed-file hashes, passed 84 targeted tests, and ran stock 2.4 from the modeled boot reset to the first detailed frame after the exact 30-second virtual input. Boot and main reset were observed; the frame matched its same-event guest memory. The pinned Docker image was already cached and the host was macOS ARM64.

The first attempt stopped before creating a commit because the complete staged diff contained three whitespace findings. Two occur in hash-pinned stock model inputs, and one is in a research document. Their bytes were retained to avoid silently changing the validated model. This is an explicitly recorded outstanding diff-check finding, not a clean whitespace audit. Privacy, provenance and license review are also incomplete. The original public repository still does not contain this candidate; P03 remains unverified.

The independent checkout and verified duplicate run inputs were removed. The private candidate and report were retained. The reported free-space delta covers only the continuation after the initial clone and failed check and includes other activity and retained artifacts.
