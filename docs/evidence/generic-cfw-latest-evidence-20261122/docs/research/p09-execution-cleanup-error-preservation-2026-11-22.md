# Execution and cleanup error preservation

> Historical research record. References to current behavior, tests and browser or simulator observations describe the original experiment and were not revalidated during retention. Original captures and generated reports are not included here.

A timeout from the Renode execution was previously replaced if owned-container cleanup also raised an error. Conversely, a timeout in cleanup alone was classified as an execution host timeout. The root cause was an exception raised from `finally`, which replaced the original execution exception.

The executor now tracks only its own active execution exception, keeps it primary, and attaches the cleanup error separately. Cleanup failure after successful execution raises a distinct runner error. A recorded observer-setup failure also retains a simultaneous cleanup error. The generic dashboard includes that cleanup error as trace-quality information. The owned-container journal and recovery checks remain in place; cleanup failure is not treated as successful removal.

Regression tests first reproduced both wrong classifications. Further tests cover a caller already handling an unrelated exception, nonzero guest process exit with cleanup failure, startup-marker plus cleanup failure, and the dashboard model. These are controlled failure injections, not real Docker failures. The native execution, process recovery, generic probe and workbench suites passed 13, 9, 57 and 52 tests respectively.

A real one-virtual-second Faceclaw 38 package boot smoke executed through Docker during development, reached its virtual limit with 10,491,000 recorded instructions, zero CPU fault registers and no recorded unhandled accesses; its process journal recorded removal. The smoke predates the final cleanup-error-only refinements and does not test a real cleanup failure. The report and logs remain in the private capture; four verified reproducible input/fill copies were removed. Reported free space rose 7,901,184 bytes, potentially including concurrent activity. No physical device was accessed.

The generic runner changed, so earlier P02 and P04 evidence hashes no longer match. They require independent scope revalidation; passing these tests does not justify refreshing those claims automatically. Remaining failure-report gaps include preservation of the original failure if HTML generation itself fails and identifying an unrecognized input in startup reports.
