# Preserve execution errors and reports during package metadata updates

If a package-backed virtual run failed and updating its report metadata also failed, the metadata exception could replace the original execution failure. The command now retains the original execution exception and separately reports ordinary metadata errors. If execution succeeded, a metadata error still causes the command to fail.

Report metadata is written to a temporary file in the same directory and replaced only after the write succeeds. A simulated replacement failure preserves the original report bytes. This avoids a partial metadata update overwriting the earlier report; it does not guarantee recovery from every filesystem or machine failure. Unusual exceptions outside the handled file/JSON/type errors may still supersede the original error.

Both error-precedence cases and the replacement-failure control passed; the package CLI selection passed 5 tests and the generic host selection passed 173 tests. These are host-side tests using synthetic inputs; no guest execution or physical device operation was performed.
