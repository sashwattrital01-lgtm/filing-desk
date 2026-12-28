# Filing Desk

## Research question

What changed in a company’s financial results, and where is it reported?

Build an offline multi-company annual report question-answering assistant over real SEC 10-K filings, including audited financials and section evidence. Fetch with compliant source identification or public mirrors. Use retrieval plus grounded, computed answers for free-text financial questions, include filing/section links and abstain on unsupported queries. No keys or large copyrighted text. Score real query evaluation vs baseline. POST /api/v1/ask {question,company} returns {answer,sources,abstained} with documented company choices.

[Project brief](https://www.instagram.com/reel/DhAjDjyybkK/) · Annual report assistant · Copilot

## Engineering contract

The specialist owns the entire functional analytical core. Work exclusively inside this repository on the assigned feature branch. The lead owns all web UI, shared service integration, verification and publishing. Use no other repository for edits. Read this file and ARCHITECTURE.md, check git status, log your handoff here. Exclude credentials, bulk data, private rows, caches and environments. Do not publish or delegate. Run the work and commit only relevant files.

Use Python 3.11 with uv, a root package `engine/` with `__init__.py` exporting `catalog()` and `analyze(params)`, `python -m engine.build` for repeatable data and analysis, `tests/` for pytest. Supply pyproject.toml and uv.lock. Include fastapi, uvicorn, reportlab, httpx, pytest and ruff as dependencies along with what you use. No project installation required. The application must work from its own checkout offline with permitted compact derived results. Cache large raw data in ignored data/raw/. Public ingestion must use timeouts, retry, validation and recovery. Include reproducible scripted EDA, baseline and held-out metrics, trained artifact or deterministic backtest with provenance. Provide docs/methods.md with exact math, data URL, licensing, rebuild instructions and limitations. Test data integrity, timing/leakage, metrics, parameters and deterministic outcomes. No mock, placeholder or hardcoded outputs. Explicit simulations are allowed where specified.

### Interface to the common service

Return plain JSON-safe Python dicts, lists and scalars. Finite numbers only. All listed keys required unless marked optional. Endpoint code is provided separately, so do not edit service.py. If the brief requires extra functionality export `custom_routes(app)` from engine to attach dedicated FastAPI routes. Document and test those endpoints.

- `catalog()` returns `{title, description, source, source_url, snapshot, methods, controls}`. All are strings except methods (list of explanatory strings) and controls (list). Include data time span and source type. Use absolute public source URL.
- Each control is `{key,label,type,default}`. Type `select` adds `options:[{value,label}]` with string values and string default. Type `range` adds numeric `min,max,step` and numeric default, optional string unit. Type `date` adds ISO min,max and default. For date ranges use start and end. Set useful meaningful defaults. Use 3–6 controls. At least one control must change a decision or measured outcome.
- `analyze(params)` receives a dict of normalized values in catalog types, merges any missing defaults itself, and raises ValueError for invalid combinations. Return `{metrics,chart,rows,note,extra}`. Include a useful reason for supported empty results. Provide sensible limits on work and payload. No network or training per request.
- `metrics` is a list of exactly four `{label,value,unit,detail}`. Value is numeric or null for undefined. Unit and detail are strings. Include a meaningful comparison vs baseline or prior period in detail where applicable. Percent values use 0–100 scale.
- `chart` is `{title,unit,a,b,points}`. a and b are short names of TWO directly comparable numeric series in the same units, e.g. measured vs predicted. points is a list of `{x,a,b}` with x being a date, category or label string and a,b finite numbers or null. Optional lo,hi for bands. Aim for 12–500 points. Preserve peaks and correct aggregation. Never invent observations to fill gaps.
- `rows` is a list of flat dicts with consistent human-readable keys, primitives only, e.g. event, score, action and actual outcome. Expose meaningful evidence, not KPI copies. Name exclusions and units in `note`, a short plain text string. `extra` is a dict for project-specific structured data, possibly empty. No HTML.
- Common service will provide GET /healthz, /api/v1/catalog, /api/v1/analyze and /api/v1/report.csv or report.pdf with query controls. It binds evidence, charts, reports and the UI to the same inputs.

### Handoff

Append exact modules and schemas, data dates, refresh commands, actual metrics, test counts, limitations and any extra API contract. Run uv sync --python 3.11, uv run --locked pytest -q, uv run --locked ruff check . and uv run --locked ruff format --check . before returning. Commit and record the commit in .ai/STATE.md. The lead will make the final handoff after integration.


## Integration checks

Use branch `feat/analytics`. Keep the trained demo compact, CPU only, offline, and quick. Set `[tool.uv] package = false`. If PyTorch is necessary use a CPU wheel index with uv. Test `uv run --locked python verify_analysis.py --core`. Default and neighboring settings must have evidence and chart points. Expose example questions and valid company ids in `extra` and document the exact schema. Document source citations, dependencies and data rights. Only use permitted evidence for distribution. Supply original code and validation. Do not edit outside this repository, build UI, edit service.py, or publish.

## Module log

Add analytical handoff here.

### Copilot — 2026-12-28

- Implemented `engine/` with `catalog()`, `analyze(params)`, SEC ingestion, deterministic financial phrase retrieval, metric evaluation, and `custom_routes(app)`. `custom_routes` attaches `POST /api/v1/ask`, accepting `{"question": "...", "company": "AAPL|MSFT|AMZN"}` and returning `{"answer": string, "sources": list, "abstained": bool}`; invalid companies/questions return HTTP 422. Sources include issuer, filing date/form, fiscal period, Item 8 statement, measure, value/unit, and the linked SEC 10-K.
- `analyze` returns the contracted four metrics, reported vs prior-fiscal-year chart, flat per-year evidence rows, plain-text note, and `extra` with example questions, company choices, QA example/schema, benchmark results, and available-company count. Controls are company, measure, and years.
- Snapshot: 21 issuer-years, FY 2018–2026 overall; AAPL FY 2018–2026, AMZN FY 2020–2025, MSFT FY 2021–2026. Five USD-million facts (revenue, operating income, net income, operating cash flow, total assets) come from each period's own 10-K when its accession-to-document mapping is available. The snapshot is `data/derived/financials.json`; large SEC JSON caches stay ignored in `data/raw/`.
- `docs/methods.md` records source URLs, data rights, inclusion logic, math, QA schema, evaluation, limitations, and refresh commands. Use Python 3.11; set `SEC_USER_AGENT` with a descriptive project identifier and valid contact email before fresh SEC requests, then run `uv run --locked python -m engine.build --refresh`. The checked-in derived snapshot supports offline request-time operation.
- Evaluation: 15 labeled queries; intent accuracy 100% (15/15) vs 33.3% canonical-keyword baseline (5/15), +66.67 percentage points; local evidence coverage 100% (15/15). `pytest`: 10 passed. Locked Ruff lint and format checks passed. `verify_analysis.py --core`: PASS; default and neighboring controls returned evidence/chart points.
- Limits: numeric XBRL facts only; no filing narrative retrieval or causal explanations. SEC recent submission mappings constrain as-filed history for AMZN and MSFT; uncovered years are omitted rather than cited to a later comparative filing. No UI or service implementation included.

## Service integration

Verified 369da87 with the FastAPI service on 28 December 2026. The 23 Python tests passed, including evidence checks against the installed engine. The service normalizes query inputs and tags each response with an identifier derived from the inputs and the result. CSV and PDF export routes share the same identifier. Run uv run --locked python -m pytest -q to verify the integration.

## Web release

The React and TypeScript application lives in `web/src`. The project-specific controls and results are in `Experience.tsx`. The dashboard reuses the service parameters in the URL and both downloads. The default response, alternative settings, phone widths, retry behavior and evidence table are exercised in `web/tests`. The release check passed 23 Python tests and 6 browser tests, including all 3 catalog controls. The original brief above records design intent. See [methods](docs/methods.md) for the implemented assumptions.
