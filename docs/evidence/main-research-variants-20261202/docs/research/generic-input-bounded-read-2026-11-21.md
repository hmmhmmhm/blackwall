# Bounded firmware input reads

Generic preflight and execution-copy reads now require regular files and limit the number of bytes read to the relevant mapping size plus one. File type and size are checked on the opened descriptor, and the extra byte detects growth beyond the limit. Execution-copy hash and vector checks remain in place. Nonblocking open avoids waiting on a FIFO if the input changes between the path check and opening on platforms that support it.

The 41 generic input tests passed, including regular-size boundaries, directory and FIFO rejection. A real Faceclaw 38 main and stock 2.4 boot passed CLI preflight with execution and compatibility correctly reported as unknown. [Evidence](../data/generic-input-bounded-read-2026-11-21.json). This is an input handling check; no emulator or physical hardware was used.
