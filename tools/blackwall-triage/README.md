# BLACKWALL fast triage

This read-only tool reports candidate files from an existing classification SQLite ledger and Git working tree. It does not delete, stage, commit, or push anything. The ledger is not included in the repository; supply your own compatible ledger. Reports contain local paths and should remain private.

```sh
python3 -B tools/blackwall-triage/triage.py \
  --repo /path/to/checkout --ledger /path/to/classification.sqlite3 \
  --output /path/to/private-report.json --seconds 120 --git-timeout 10
python3 -B -m unittest discover -s tools/blackwall-triage -p 'test_*.py'
```

A candidate is not proof that publication or deletion is safe. Unreadable files, sensitive patterns, large or unknown files, and incomplete Git scans need separate review. The tool does not inventory every machine file. An operating-system call can outlast the requested deadline.
