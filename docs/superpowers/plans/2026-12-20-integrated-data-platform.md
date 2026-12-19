# Integrated Local Research Platform Implementation Plan

> **For agentic workers:** Use superpowers:subagent-driven-development or superpowers:executing-plans. Track each task with its verification evidence.

**Goal:** Deliver the local browser workflow from arbitrary registered time series to saved hypotheses, chronological validation and an actual long/cash backtest.

**Architecture:** Preserve the Python/Plotly website. Add immutable SQLite research records, a bounded subprocess job bridge and additive JSON contracts. invest_backtest owns statistical validation and trading; the market repo supplies its existing regime exporter.

**Tech Stack:** Existing Python, SQLite, numpy/scipy, JSON Schema, HTML/JavaScript and Plotly. No new web framework or remote service.

## Task 1: Research engine and additive contracts (invest_backtest)

Files: `core/research_workflow/{protocol,validation,backtest}.py`, `scripts/run_research_workflow.py`, `contracts/research-workflow/v1/{request,result}.schema.json`, `tests/test_research_workflow.py`.

- [x] Write independent tests for temporal purge, train-only candidate selection, deterministic bounded block bootstrap, BY correction, next-open accounting, signal age and unavailable features; run red.
- [x] Implement `execute(request)` with strict request/result checks, canonical SHA256 inputs and atomic CLI outputs. Request fields: `contract`, `schema_version`, `operation`, `recipe_hash`, `input_hash`, `config`, `inputs`. Response echoes operation and identities plus `status`, `result`, `warnings`.
- [x] Validate candidates containing `{id,lag,samples}` where samples carry x/y dates, values, availability and label bounds. Config supplies method, expected direction, train_end, holdout_start, fold_size, min_train and inference assumptions. Select candidates using training only; purge unavailable labels at every origin.
- [x] Backtest receives frozen `signal_points`, daily `prices` and explicit `price_metadata`; config.strategy supplies threshold/direction, costs, frequency and signal expiry. Block unsupported price/corporate-action/calendar inputs. Use only available X and next session open; preserve gross/net equity, holdings, fees and benchmark.
- [x] Run `python -m pytest tests/test_research_workflow.py -q`, then engine/contract regression. Review spec compliance before quality review.

## Task 2: Immutable research repository and prepared inputs (chain_survey)

Files: `core/research_projects.py`, `core/research_inputs.py`, `tests/test_research_projects.py`.

- [x] Write persistence tests first: reopen SQLite, preserve imports, immutable snapshots, new version, shared exposed holdout history and interrupted runs.
- [x] Implement `ResearchProjects(storage)` with projects, versions, snapshots, attempts and disclosure tables. Canonical hashes cover frozen source bytes, recipe and inputs; use transactions and explicit JSON finite checks.
- [x] Prepare candidate samples through existing `series_research.analyze`; freeze all transformations and declared lag candidates. Transform signal history using existing calendar logic. Track source publication and acquisition rather than pretending acquisition is historical release.
- [x] Persist holdout disclosure before evaluation; a cloned or revised recipe using the same underlying source histories cannot reset prior disclosure. Return pre-holdout candidate evidence until explicit reveal.
- [x] Run `python -m unittest discover -s tests -p test_research_projects.py -q` and existing series tests.

## Task 3: Local jobs, market adapter and website APIs

Files: `app/platform_service.py`, `core/platform_bridge.py`, `app/research_web.py`, `tests/test_platform_service.py`, copied contract schemas.

- [x] Test missing peers, invalid hashes, failures, bounded concurrency and source changes before implementation.
- [x] Discover peers from explicit CLI/env settings or sibling checkouts. Execute Python scripts with argv lists and timeout; never cross-import another repo's core. Keep attempt directories and verify result hashes/schema.
- [x] Add API operations under `/api/platform/*` for state, save/open/version, matrix, validate/reveal/backtest/run/export and JSON execution-data import. Route GET reads through the same Host/Origin protection as existing APIs.
- [x] Query the actual market exporter using its existing snapshot with explicit capture time. Show freshness and unavailable historical coverage; do not fabricate regime history.
- [x] Use bounded background jobs, persist transitions and distinguish blocked, failed, interrupted and succeeded. Invalidate display when active settings differ from frozen recipe.
- [x] Run new API tests and existing `test_research_web.py`.

## Task 4: Browser platform workflow

Files: `app/web_research/platform.js`, `platform.css`, `index.html`, minimal hook in `app.js`, and `scripts/platform_web_smoke.mjs`.

- [x] Extend existing UI with navigation: data, relationships, hypotheses, backtest and saved research. Preserve existing charts/import/groups and add a matrix with each pair's n and dates.
- [x] Add a hypothesis form (name, mechanism, expected direction, candidate lags, method, train/holdout dates and inference assumptions), save/reopen/version, validation and explicit holdout reveal.
- [x] Add execution JSON import, long/cash settings, actionable blockers, job progress, gross/net curves, drawdown, baseline, fees and trade table. Mark TEST ONLY datasets visibly.
- [x] Export full JSON and Chinese Markdown report; check current selection against frozen recipe before running; allow restoring the frozen selection explicitly.
- [x] Exercise real browser workflow, reload persistence, failed inputs, stale results and narrow viewport. Inspect screenshots and require no page errors.

## Task 5: Delivery and local launch

Files: `docs/local-data-platform.md`, `README.md`, `run-platform.ps1`, `run-platform.sh`, CI path updates.

- [x] Document exact run commands, peer discovery, JSON schema/example, unknown data semantics and real data limits; include an explicitly TEST ONLY end-to-end fixture.
- [x] Verify chain analysis/ABF, engine/contract and market regressions; run the full browser smoke against actual peer CLIs.
- [x] Review final diff, commit verified changes and retain a runnable local URL. Integrate changes into original feature checkouts only after verifying unrelated user changes are preserved; do not publish or merge main.

## Verification evidence

- chain_survey: 565 passed, 12 skipped, 243 subtests passed (full tests and contract_tests).
- invest_backtest: 487 passed, 29 skipped (full tests and contract_tests).
- market-temperature-dashboard: 87 passed (tests and contract_tests).
- Both browser smoke scripts passed against real local peer CLIs. Desktop and 390px screenshots inspected.
- Independent spec and quality reviews approved engine and website after temporal, disclosure, lifecycle and resource-bound fixes.
- Implementation stays on local feature branches; no remote push or main merge.
