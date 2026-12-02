# Untimed UART requests in boot reports

> This is a historical local record. The six boot-report tests passed in the
> review checkout on 2026-11-29. The browser checks and retained captures
> described below were not independently repeated for this record.

The pinned boot report builder retained outbound UART request records in its model, but the report UI displayed only the separate `untimed_packets` list. The builder now also puts each request into that list with its UART channel, byte data, identifier and an explicit `time unavailable` label. No timestamp is inferred, and the original structured requests remain available.

The focused test reproduced the missing list and passed after the fix; the six boot-report tests passed. A report regenerated from a retained normal virtual boot capture included all four recorded requests in `report-data.js` with unavailable time labels. A local browser check opened its Tools panel and confirmed that all four untimed request entries were visible. The temporary browser session and local server were closed. No guest was rerun and no physical hardware was accessed. The report still presents inferred component highlights; their precise interpretation requires separate review.
