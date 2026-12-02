# PCB highlight provenance labels

The PCB view derives its highlights from virtual events such as checkpoints, UART records and frame observations. In particular, the SoC highlight is not a separate measurement of physical component activity. The visible caption now says `Event-based highlights`; component accessibility labels and the caption tooltip explain that highlights are inferred from recorded virtual events and do not measure physical activity or its duration. Approximate and illustrative position labels remain.

A report regenerated from a retained virtual boot capture was opened locally in a browser; the SoC and IMU accessibility labels included the new provenance explanation. The visible caption was subsequently updated in both the HTML template and runtime. JavaScript syntax validation and six report tests passed. The browser session and local server were closed. This changes presentation only; no guest was rerun and no physical hardware was accessed.
