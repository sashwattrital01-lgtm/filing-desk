"""Catalog and evidence-rich annual financial trend analysis."""

from __future__ import annotations

from typing import Any

from .facts import COMPANIES, METRICS, load_snapshot, records_for_company
from .qa import _percent_change, answer_question


def catalog() -> dict[str, Any]:
    snapshot = load_snapshot()
    years = [row["fiscal_year"] for row in snapshot["records"]]
    coverage = {
        symbol: sorted(
            row["fiscal_year"]
            for row in snapshot["records"]
            if row["company"] == symbol
        )
        for symbol in sorted({row["company"] for row in snapshot["records"]})
    }
    coverage_label = "; ".join(
        f"{symbol} FY {company_years[0]}–{company_years[-1]}"
        for symbol, company_years in coverage.items()
    )
    companies = list(coverage)
    return {
        "title": "Annual filing financial results",
        "description": (
            "Compare audited annual financial facts and ask grounded questions "
            "about SEC 10-K results."
        ),
        "source": "SEC EDGAR Company Facts XBRL plus cited SEC 10-K filings",
        "source_url": "https://www.sec.gov/edgar/sec-api-documentation",
        "snapshot": (
            f"Derived snapshot built {snapshot['built_at']}; fiscal years "
            f"{min(years)}–{max(years)} overall ({coverage_label})."
        ),
        "methods": [
            "Annual 10-K facts are extracted from SEC companyfacts XBRL and normalized to USD millions.",
            "Year-over-year changes compare the same fact and company in consecutive fiscal years.",
            "Question answers are computed locally from the compact snapshot and cite the source filing and Item 8 statement.",
            "Unsupported narrative questions abstain rather than infer a cause from financial totals.",
        ],
        "controls": [
            {
                "key": "company",
                "label": "Company",
                "type": "select",
                "default": "AAPL",
                "options": [
                    {"value": symbol, "label": COMPANIES[symbol]["name"]}
                    for symbol in companies
                ],
            },
            {
                "key": "metric",
                "label": "Financial measure",
                "type": "select",
                "default": "revenue",
                "options": [
                    {"value": key, "label": value["label"]}
                    for key, value in METRICS.items()
                ],
            },
            {
                "key": "years",
                "label": "Fiscal years shown",
                "type": "range",
                "default": min(5, max(1, len(years) - 1)),
                "min": 1,
                "max": min(6, max(1, len(years) - 1)),
                "step": 1,
                "unit": "years",
            },
        ],
    }


def analyze(params: dict[str, Any]) -> dict[str, Any]:
    """Return four comparable metrics, a paired trend, and filing evidence."""
    controls = {item["key"]: item for item in catalog()["controls"]}
    normalized = {key: control["default"] for key, control in controls.items()}
    normalized.update(params)
    _validate(normalized, controls)

    snapshot = load_snapshot()
    company = normalized["company"]
    metric = normalized["metric"]
    rows = sorted(
        records_for_company(snapshot, company), key=lambda row: row["fiscal_year"]
    )
    if not rows:
        raise ValueError(f"No filing records are available for {company}.")
    selected = rows[-normalized["years"] :]
    definition = METRICS[metric]
    selected = [row for row in selected if row["values"].get(metric) is not None]
    if not selected:
        raise ValueError(f"No {definition['label']} facts are available for {company}.")

    points = []
    evidence = []
    for row in selected:
        prior = next(
            (
                candidate
                for candidate in rows
                if candidate["fiscal_year"] == row["fiscal_year"] - 1
            ),
            None,
        )
        value = row["values"][metric]
        prior_value = prior["values"].get(metric) if prior else None
        points.append(
            {
                "x": f"FY {row['fiscal_year']}",
                "a": value,
                "b": prior_value,
            }
        )
        evidence.append(
            {
                "company": row["company"],
                "fiscal year": row["fiscal_year"],
                "filed": row["evidence"][metric]["filed"],
                "filing fiscal year": row["evidence"][metric]["filing_fiscal_year"],
                "measure": definition["label"],
                "reported value": value,
                "prior-year value": prior_value,
                "filing": row["evidence"][metric]["url"],
                "section": definition["section"],
                "unit": definition["unit"],
            }
        )

    current = selected[-1]["values"][metric]
    prior_row = next(
        (
            row
            for row in reversed(rows[:-1])
            if row["fiscal_year"] == selected[-1]["fiscal_year"] - 1
        ),
        None,
    )
    prior = prior_row["values"].get(metric) if prior_row else None
    change = current - prior if prior is not None else None
    yoy = _percent_change(prior, current) if prior is not None else None
    first, last = selected[0], selected[-1]
    elapsed = last["fiscal_year"] - first["fiscal_year"]
    cagr = (
        ((last["values"][metric] / first["values"][metric]) ** (1 / elapsed) - 1) * 100
        if elapsed > 0 and first["values"][metric] > 0 and last["values"][metric] >= 0
        else None
    )
    metrics = [
        {
            "label": f"FY {last['fiscal_year']} {definition['label'].lower()}",
            "value": current,
            "unit": definition["unit"],
            "detail": f"From SEC 10-K filed {last['evidence'][metric]['filed']}.",
        },
        {
            "label": "Year-over-year change",
            "value": yoy,
            "unit": "%",
            "detail": (
                f"Compared with FY {prior_row['fiscal_year']}."
                if prior_row
                else "No consecutive prior-year fact is available."
            ),
        },
        {
            "label": "Year-over-year amount change",
            "value": change,
            "unit": definition["unit"],
            "detail": (
                f"Current less FY {prior_row['fiscal_year']}."
                if prior_row
                else "No consecutive prior-year fact is available."
            ),
        },
        {
            "label": f"{elapsed}-year CAGR",
            "value": cagr,
            "unit": "%",
            "detail": (
                f"FY {first['fiscal_year']} to FY {last['fiscal_year']}; "
                "undefined for nonpositive starting values."
            ),
        },
    ]
    note = (
        "Values are USD millions; percentage changes use the absolute prior-year "
        "value as denominator. Missing prior-year filings are null, not imputed. "
        "Citations identify SEC Item 8 statement locations; no narrative text is "
        "stored. Only consecutive fiscal years appear in the lagged comparison."
    )
    example_question = (
        f"How did {definition['label'].lower()} change for "
        f"{COMPANIES[company]['name']}?"
    )
    qa = answer_question(example_question, company, snapshot)
    return {
        "metrics": metrics,
        "chart": {
            "title": f"{COMPANIES[company]['name']} {definition['label']}",
            "unit": definition["unit"],
            "a": "Reported value",
            "b": "Prior fiscal-year reported value",
            "points": points,
        },
        "rows": evidence,
        "note": note,
        "extra": {
            "example_questions": [
                example_question,
                f"What changed in {COMPANIES[company]['name']}'s financial results?",
                (
                    f"What was {definition['label'].lower()} for "
                    f"{COMPANIES[company]['name']} in FY {last['fiscal_year']}?"
                ),
            ],
            "companies": [
                {"id": symbol, "name": COMPANIES[symbol]["name"]}
                for symbol in sorted(COMPANIES)
            ],
            "question_answer_example": qa,
            "question_answer_schema": {
                "request": {"question": "string", "company": "company id"},
                "response": {
                    "answer": "string",
                    "sources": "array of filing evidence objects",
                    "abstained": "boolean",
                },
            },
            "evaluation": snapshot["evaluation"],
            "available_company_count": len(
                {row["company"] for row in snapshot["records"]}
            ),
        },
    }


def _validate(params: dict[str, Any], controls: dict[str, dict[str, Any]]) -> None:
    if set(params) != set(controls):
        unknown = set(params) - set(controls)
        raise ValueError(f"Unknown control(s): {', '.join(sorted(unknown))}")
    company = params["company"]
    if not isinstance(company, str) or company not in {
        option["value"] for option in controls["company"]["options"]
    }:
        raise ValueError("company must be one of the catalog choices.")
    metric = params["metric"]
    if not isinstance(metric, str) or metric not in {
        option["value"] for option in controls["metric"]["options"]
    }:
        raise ValueError("metric must be one of the catalog choices.")
    years = params["years"]
    if type(years) is not int or not (
        controls["years"]["min"] <= years <= controls["years"]["max"]
    ):
        raise ValueError("years must be an integer within the catalog range.")
