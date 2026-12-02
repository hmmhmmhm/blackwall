# Historical generic boot tracker retention

The generic boot tracker and its fixed scope describe a historical, separate project scope. Its plan and P01 acceptance record describe their original dates; they do not establish the current status of the overall project.

The retained P01 claim is an exact transcription of the P01 entry in the historical local claim ledger. It is stored separately from the default claims file, because the complete historical ledger and its supporting evidence have not yet been reviewed for retention. Recheck the retained claim against the committed files with:

```sh
python3 tools/cfw_progress.py report --claims docs/data/generic-cfw-p01-historical-claim.json
```

The tracker verifies hashes and dependencies, not the truth of a claim. A P01 score applies only to this historical tracker criterion and is not a firmware readiness or overall project completion score. With no default claims file, a report without `--claims` returns zero for this scope; that also is not an overall project completion score.
