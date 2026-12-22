# Fundamental Research data service

The complete product is [Research Platform](https://github.com/wesleylai1123/research-platform). This component supplies source-backed evidence and stateless data preparation. It owns no browser workspace, research database or background job queue.

Run `python scripts/research_data_service.py --stdio` with one request on stdin, or pass `--request PATH --output PATH`. File output is replaced atomically on success and removed before a failed attempt; request/output paths must differ. Input is limited to24MiB. No network collection occurs through this interface.

Requests use `ResearchDataRequestV1`, `schema_version:1.0.0`, `operation`, `payload` and `input_hash`. The hash is SHA256 of compact sorted-key UTF-8 JSON with Unicode unescaped and finite numbers only. Responses echo operation/hash and return `ResearchDataResultV1`, status, result and error. Exact schemas are under `contracts/research-data/v1` and shared with the platform.

| Operation | Payload | Result |
| --- | --- | --- |
| health | object | service name, interface version, supported operations |
| catalog | object | full source series including observations and original metadata |
| preview | CSV text | header and first five rows |
| import | text, filename, date_column, columns, optional available_column/source/unit/frequency | full imported series with acquisition time and unknown vintage status |
| chart | series of data/transform objects and calendar options | original metadata and transformed chart points |
| analyze | full x/y sources, frequency/aggregation/transforms/lag/window/strict/period | exact calendar-aligned pair statistics and samples |
| prepare | frozen normalized recipe and two source snapshots | declared candidate samples, signal availability and provenance |
| matrix | full series, transforms by ID, calendar options | pairwise coefficients, n and each pair's actual period |

Unknown, acquisition-only and proxy history remains descriptive. New CSV imports do not acquire historical point-in-time certification merely by providing old release dates. Prepared inputs conservatively propagate max(publication,acquisition), keep missing periods, and preserve TEST ONLY sources. Raw ETF prices remain unadjusted facts; NAV/reference indices do not substitute for ETF total returns.

Historical schema IDs, owner fields, captured source bytes and old result fixtures retain their original repository identities. The current role is `data`, repository `fundamental-research`; naming does not alter historical evidence.
