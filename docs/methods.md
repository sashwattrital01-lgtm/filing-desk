# Methods and evidence

## What is included

The checked-in `data/derived/financials.json` is a compact, reproducible snapshot
of annual SEC XBRL facts for Apple (AAPL), Microsoft (MSFT), and Amazon (AMZN).
The captured coverage is AAPL FY 2018–2026 (9 years), AMZN FY 2020–2025
(6 years), and MSFT FY 2021–2026 (6 years), 21 issuer-years total. The SEC
submissions endpoint's recent filing list does not include some older primary
document mappings; years without a directly cited as-filed 10-K are excluded.
It contains five statement values per company-year: revenue, operating income,
net income, operating cash flow, and total assets. Values are normalized to USD
millions. Each value carries the SEC accession's filing date and URL; the
evidence label identifies the relevant audited Item 8 statement. No 10-K prose,
raw filing payload, or credentials are distributed.

The input is SEC EDGAR Company Facts
(`https://data.sec.gov/api/xbrl/companyfacts/CIK{CIK}.json`) and submissions
(`https://data.sec.gov/submissions/CIK{CIK}.json`), with public filing documents
at `https://www.sec.gov/Archives/edgar/data/{CIK}/{accession}/{primaryDocument}`.
SEC API documentation: <https://www.sec.gov/edgar/sec-api-documentation>.
EDGAR data is publicly accessible; this project provides links and derived
numeric facts, not a bulk copy of filing text. Public access is not a blanket
copyright license for company or third-party report content; reuse any source
document subject to its applicable rights.

## Rebuild

Use Python 3.11 and `uv`:

```powershell
uv sync --python 3.11
uv run --locked python -m engine.build
uv run --locked pytest -q
uv run --locked ruff check .
uv run --locked ruff format --check .
```

The first build downloads each SEC companyfacts and submissions response using
bounded timeouts, retry/backoff, JSON and CIK checks, and an identifying
`User-Agent`. Set `SEC_USER_AGENT` to a descriptive application identifier
including a valid contact email before making fresh requests. Responses are
cached under ignored `data/raw/`. Run
`uv run --locked python -m engine.build --refresh` to refetch them. Subsequent
builds use valid local response caches and do not need a network. Only the small
derived snapshot is tracked.

## Inclusion and calculations

Only XBRL facts in USD with form `10-K` are considered. Duration facts must span
300–400 days to accommodate 52/53-week fiscal calendars; instant balance-sheet
facts use the filing period end. Facts before FY 2018, non-finite values, and
comparative facts tagged to a different filing fiscal year are excluded. For
each company, metric, and fiscal year, the earliest eligible observation from
that fiscal year's own 10-K is
selected to avoid using a later filing's comparative/restated value. It is
linked to the filing's `primaryDocument` in the SEC submissions record. Annual
rows are retained only when all five measures have evidence-backed observations.

For measure value \(x_t\), the year-over-year amount change is
\(x_t-x_{t-1}\); percentage change is
\(100(x_t-x_{t-1})/|x_{t-1}|\). A zero prior value has undefined percentage
change. The displayed CAGR is
\(100((x_n/x_1)^{1/N}-1)\), where \(N\) is the elapsed fiscal-year count,
when the starting value is positive and the ending value is nonnegative;
otherwise it is null. No gaps are interpolated.
The chart's two series are the reported value for FY \(t\) and its reported
value for FY \(t-1\), aligned at \(t\); a missing adjacent year is null.

## Question interface

`engine.custom_routes(app)` attaches `POST /api/v1/ask`. Request JSON is
`{"question":"How did revenue change?","company":"AAPL"}`. Company IDs are
`AAPL`, `MSFT`, `AMZN`. The response is
`{"answer":"...","sources":[...],"abstained":false}`. A source object includes
`company`, `filing_date`, `filing_fiscal_year`, `form`, `period`, `section`,
`metric`, `value`, `unit`, and `url`. Unsupported questions, including causal or
narrative requests, return an explanatory answer, `sources: []`, and
`abstained: true`. Invalid input is
HTTP 422. Supported questions identify a financial measure using deterministic
phrase retrieval, then compute the current/prior-year facts locally. Broad
results questions summarize the five available facts. The engine is offline at
request time; it does not claim that a numeric change explains its cause.
The analysis result's `extra` object has `example_questions: string[]`,
`companies: {id,name}[]`, `question_answer_example` matching the request and
response shapes above, `question_answer_schema` with those two shape
descriptions, `evaluation` with benchmark counts and scores, and
`available_company_count: integer`.
Each analysis evidence row links the selected measure's own filing and includes
its filing fiscal year so the cited source matches the reported value.

## Evaluation and limits

`engine.evaluation.QUERIES` contains 15 manually labeled financial questions,
balanced across the three companies and five statement measures. The scripted
held-out score measures exact metric-intent selection and whether each labeled
company/metric pair has local fact evidence. It compares phrase retrieval with
a canonical-metric-name keyword baseline. This is a small authored benchmark,
not an independent test of natural-language understanding or a causal-QA
system. On the included set, intent accuracy is 100.0% (15/15) versus 33.3%
(5/15) for the baseline, a 66.67 percentage-point gain; question evidence
coverage is 100.0% (15/15). The generated scores are recorded in the snapshot and exposed under
`analyze(...)[\"extra\"][\"evaluation\"]`.

Companyfacts provides standardized numeric XBRL facts, not report narrative.
The local assistant can cite the audited Item 8 statement in an official filing,
but cannot search for a textual management explanation, footnote passage, or
business driver. Coverage is limited to five USD-denominated measures, three
issuers, and the periods present in this snapshot. No investment advice is
provided.
