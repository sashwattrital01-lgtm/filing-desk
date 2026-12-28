# Filing Desk architecture

## Research question

What changed in a company’s financial results, and where is it reported?

Build an offline multi-company annual report question-answering assistant over real SEC 10-K filings, including audited financials and section evidence. Fetch with compliant source identification or public mirrors. Use retrieval plus grounded, computed answers for free-text financial questions, include filing/section links and abstain on unsupported queries. No keys or large copyrighted text. Score real query evaluation vs baseline. POST /api/v1/ask {question,company} returns {answer,sources,abstained} with documented company choices.

## Data flow

```mermaid
flowchart LR
  A[Source and manifest] --> B[Validated local snapshot]
  B --> C[EDA and checks]
  B --> D[Baseline and evaluation]
  D --> E[Scenario engine]
  E --> F[FastAPI]
  F --> G[Web application]
  F --> H[CSV and PDF]
```

The analytical package owns source validation, transformations, scoring and scenarios. The API normalizes requests, records the run identity and serves outputs. The web client presents the returned evidence. Every specialist records units, state, limitations and tests in [CONTEXT.md](CONTEXT.md). A clean checkout must reproduce the included demonstration without credentials.
