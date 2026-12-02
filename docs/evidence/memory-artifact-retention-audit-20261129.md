# Historical memory artifact retention audit

A local retention review on 2026-11-29 rehashed 1,339 memory files and matched each file's exact path and SHA-256 against a nearby experiment manifest. These files were retained as referenced evidence. This includes 45 files containing a uniform `0xA5` fill; their identical contents do not remove the manifest references associated with each experiment.

The review then examined 4,567 other memory files. For 3,269, a nearby retained script contained a same-line `WriteAllBytes` and `ReadBytes` statement naming the file. The review recorded the current artifact hash and the script hash in the local classification record. It found no such selected statement for the remaining 1,298 files. The search covered only selected nearby source files and statement forms.

These observations do not prove that a particular script created a file, establish the origin of data loaded into the emulated memory, or establish that a physical device was or was not involved. The source inputs, privacy, redistribution rights, and recovery dependencies remain unresolved. The memory files remain in place and are not included by this retention step; no emulator or physical device was run for the review.

A further review matched 667 current files by basename, size, and SHA-256 to export entries in adjacent historical Renode logs. These were retained as referenced evidence. One additional file differed from its logged export hash. A retained regression report describes a tampered-export rejection for that case; its audit hash agrees with the logged hash rather than the current file. The review retained the file, log, and reports and did not rerun the regression or determine whether the file changed after that historical test.

The review also matched 54 SRAM fixture files to nearby case-labelled input records: the case label matched a path component, and the recorded SRAM SHA-256 matched the current file. The fixtures remain as referenced experiment inputs. This association does not establish who produced them or the origin and distribution terms of their contents.

Another 30 memory files matched the filename and SHA-256 in an adjacent snapshot's image list and were retained as referenced evidence. The association does not establish the origin or distribution terms of the input data.

For 183 other memory files, a nearby script constructs output filenames from case and scenario labels, and a nearby report lists labels matching the filenames. Their current file, script, and report hashes were recorded locally. This association does not prove that the script generated the current files or resolve the input provenance and distribution rights.

A separate 39 memory files matched case-scenario or case-owner output names constructed by nearby scripts and case labels in their associated reports. Their current file and related source hashes were recorded locally; actual generation, input provenance, and distribution rights remain unverified.

A later bounded search of each artifact's directory and up to two ancestors found 184 additional files named in a same-line memory-read/file-write statement. The current artifact and source hashes were recorded locally. As with the earlier writer search, this is an association, not proof that the statement created the current file or that the loaded inputs are redistributable.

The current hashes of 27 `sram-second.bin` fixtures matched the `native_sha256` values in their adjacent shape records. They remain as referenced experiment evidence; the association does not establish the producer or the rights to the underlying inputs.

For 25 other memory files, nearby source code contains a file-read call naming the same basename. The review recorded the current file and source hashes. This bounded association does not prove that the code read the current file or establish the input's origin or rights, so the files remain in place.

Nearby source files also contain `LoadBinary` commands naming 23 other memory artifacts. The review recorded the current artifact and source hashes; it did not verify command execution, the identity of the loaded input, or distribution rights.

Eighteen blocked and awakened SRAM files matched their respective SHA-256 fields in adjacent experiment reports. They remain as referenced evidence; the report association does not establish their producer or the rights to underlying inputs.

Seven more SRAM files matched specific hash fields in adjacent reports or snapshots. Sixteen others shared a hash with a nearby JSON value, but that match alone did not establish the value's relationship to the file; those files remain under provenance review.

For the final 24 files in this review group, the current hashes were recorded but the selected nearby JSON search found no matching digest. Twenty-two hashes matched previously recorded archive-content groups; restoration was not revalidated in this step. The other two had no prior archive-group match. All 24 remain in place for decisions about origin, recovery dependencies, and redistribution.
