# Faceclaw capture audit implementation plan

**Goal** Make the pinned Faceclaw main-reset capture independently auditable without confusing historical output with evidence from the current launcher.

**Architecture** The Faceclaw runner keeps its existing CLI invocation and produces a private capture beneath the requested output. A shared auditor checks historical and versioned captures with explicit provenance distinctions. Rendering reads only the audit summary and verified frame.

**Implementation and checks**

1. Add a retained-capture CLI test before adding the option. Set `BLACKWALL_FACECLAW_LEGACY` to the private known exact capture. Confirm the current CLI rejects `--capture`.
2. Add file containment, model pin, native touch export, callback, fault, and stopped SRAM checks to `tools/faceclaw_main.py`. Implement the competing CLI inputs in `blackwall`. Audit an untouched capture, then check independent changes to the frame, callback, guard list, model and log.
3. Add fresh-capture tests for the pinned image and launcher, execution outcome, copied input hashes, and the passive frame-source record. Derive the observer from the pinned runtime. Keep the public report separate from raw files. Validate retained evidence before one fresh original run.
4. Independently audit the fresh capture and reject tampered provenance. Run the focused and project tests, check the final diff and update the Faceclaw documentation. The integration owner handles commits.
