# Additional touch after the original stock 2.4 boot

The original stock 2.4 bootloader handed off to original main, which produced its first detailed frame using the existing wake touch. In the same virtual run, a second touch entered through GPIO27 and IOM5, reached the original UI command handler and callback cleanup, and produced five new completed guest frames.

| Observation | Touch | No-input control |
| --- | ---: | ---: |
| Stabilization after first detailed frame | 400 ms | 400 ms |
| Observation window | 200 ms | 200 ms |
| Completed frame count | 13 → 18 | 13 → 13 |
| Additional IOM5 reports and four-byte reads | 1 and 4 | 0 and 0 |
| Changed pixels from settled frame to end of window | 3,790 | 0 |

The nearest completed frame before the accepted GPIO edge was index 12 at tick 20,871,366,000. The edge occurred at tick 21,056,752,000. The first new frame was index 13 at tick 21,077,329,000 and differed from index 12 by 32 pixels. Index 17 at tick 21,247,207,000 was the last new frame. Counts come from byte comparisons of the original 576×288 guest frame buffers.

The touch and control used identical emulator components, firmware, initial memory, and relative 400 ms stabilization and 200 ms observation durations. Their first detailed frames, settled frames and input starting counters matched. Their absolute virtual start ticks differed by 120,120,000 ticks; the control was not a replay of the same complete machine snapshot. An independent audit accepted the unchanged default boot profile separately and verified the original boot and wake touch in both derived captures. The 250 µs virtual GPIO pulse, incoming IOM5 report and replies to original UART requests were accepted. At injection, the register file, instruction count, time and SRAM matched their immediate pre-injection values. The no-input control produced no new frame in its 40 samples. Both runs had no recorded CPU, GPU or tracked guard faults.

Run the experiment with `python3 -B tools/probe_post_screen_touch.py --output <fresh-private-directory> --baseline <untouched-stock-capture>`. Audit a retained pair with `--audit-existing` and the same `--baseline`. The tool writes the paired report as `post-screen-touch-audit.json`. Both paths must be private Blackwall paths; matching stock firmware inputs must be supplied separately. The native evidence is retained privately under `simulator/post-screen-touch-bw0622-sol-03`. The experiment covers one declared virtual input and one firmware configuration. Virtual ticks do not measure physical latency. No physical device or firmware distribution was involved.

## Generate the report

Re-audit the retained pair and untouched baseline, then generate a new private report:

```sh
python3 blackwall post-screen-report \
  --pair /path/to/private-pair \
  --baseline /path/to/private-untouched-capture \
  --output /path/to/new/private-report
```

The three paths must be under the private Blackwall support directory and outside the repository. The command rejects failed paired audits, mismatched artifact hashes, and inconsistent frame counts. The Touch compare panel labels this as a **post-screen** input while retaining the original wake event. It displays the nearest strictly later frame and the last observation separately; the base boot timeline still ends at the first screen. The no-input control is shown separately. Do not publish the generated report or its private inputs.

To view it using the locally verified HTTP path, serve that private report only
on loopback and open `http://127.0.0.1:8765/`; stop the server with Ctrl+C:

```sh
python3 -m http.server 8765 --bind 127.0.0.1 --directory /path/to/new/private-report
```

This dedicated report is built in a private temporary directory and delivered
with owner-only directory permissions. It removes the remote `model-viewer`
script and uses a content-security policy that blocks outbound connections;
the 3D viewer is therefore unavailable in this report. The regular report is
unchanged and retains its separately documented CDN behavior.

The unmodified generated report was served on loopback with a restrictive content-security policy that blocked the external `model-viewer` CDN. In minimized Safari, DOM text showed the accepted post-screen tick, 32 nearest and 3,790 final changed pixels, and the zero-pixel control. All five 576×288 frame and difference images loaded; the enhanced-preview switch changed only frame sources. This verifies the comparison panel's DOM and image loading under that local-server configuration, not the 3D viewer, an offline `file://` launch, or a visual screenshot.

After hardening, the dedicated owner-only report was also served unmodified on
loopback without adding server-side security headers. Safari confirmed its
embedded policy blocked connections, the 3D-disabled notice was present, all
five images loaded, and the 32/3,790/0 counts appeared. This was a DOM and image
loading check; no `file://` or visual screenshot result is claimed.

The owned Safari window and loopback server were closed after verification. Two intermediate private reports and a temporary DOM helper were removed (11,424,349 logical bytes); physical APFS space recovered was not measured. The final private report and audit inputs remain available.
Five later intermediate report directories were also removed after 11 relevant
HTML, JavaScript, and image files in the browser-tested copy were verified
byte-identical to the retained final report (28,561,107 logical bytes removed;
physical savings not measured).
One superseded secure intermediate was removed after the same comparison
(5,712,355 logical bytes; physical savings not measured).

## Run from a prepared Docker volume

Prepare the stock volume and pinned Docker image using the
[setup instructions](../../README.md#getting-started). Supply your own matching boot and
main images; the repository does not distribute them. The default volume is
`blackwall-assets`; pass `--volume NAME` to use a different prepared volume.

The integrated command creates a new owner-private workspace, extracts and
checks the pinned inputs from the selected Docker volume, and runs three new
captures: an untouched normal boot, a no-input control, and a post-screen
touch. It independently audits the captures and only renders the report when
the paired audit passes. The workspace retains the absolute capture and asset
locations needed for later audits.

```sh
python3 blackwall report --scenario post-screen-touch --serve
```

The source gate checks the canonical stock24 component pins, the hashes and
sizes of boot, main, SRAM, and ITCM inputs, and the asset basenames required by
the pinned Renode script before launching a container. The command prints the
new workspace and report locations. The loopback server serves only the report
directory; the report's content security policy blocks external scripts and
connections. Stop serving with Ctrl-C. Failed or interrupted emulator runs
retain their private evidence for independent inspection.

This command starts fresh captures from the volume. It does not use the older
research capture directories as inputs. No physical device or private firmware
is added to the repository.

On 2026-12-03, a clean macOS ARM64 checkout ran this command with a newly
prepared stock volume. All three captures and the paired re-audit passed. The
new touch capture measured 32 nearest-frame and 3,790 final-frame changed pixels;
the control measured zero. These are observations from that run, not expected
values or pass thresholds. Safari loaded the comparison text and six images
from the loopback server. This does not verify physical hardware, Windows,
Linux hosts, or the disabled 3D viewer.

To reopen a retained report without starting another experiment, serve its
report directory on loopback and stop the server with Ctrl-C:

```sh
python3 -m http.server --bind 127.0.0.1 --directory /path/to/workspace/run/report 8000
```
