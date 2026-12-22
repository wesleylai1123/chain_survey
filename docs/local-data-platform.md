# Complete product moved to Research Platform

The single browser platform, research database, versions, background jobs, reports and complete install/start instructions now belong to [Research Platform](https://github.com/wesleylai1123/research-platform).

Fundamental Research supplies source-backed catalog/import/calendar/preparation operations through [the stateless data service](research-data-service.md). Company/industry/ABF desktop and domain tools remain here.

Old `python app/main.py`, `run-platform.ps1` and `run-platform.sh` web entries delegate to the parent; set `RESEARCH_PLATFORM_ROOT` if it is not a sibling checkout. Existing `CHAIN_SURVEY_CATALOG` and explicit `--catalog-file` arguments remain recognized. If the legacy default `~/.chain-survey/catalog.sqlite3` exists and no other location is selected, it is passed through to the platform. The parent performs backup before adopting existing data. Keep the same localhost address/port to preserve browser chart groups.

Use the parent's migration command when moving a catalog and archived attempt files to a different directory. Do not copy a running SQLite database blindly. Original immutable source/contract identities and result fixtures keep their historical repository names.
