"""Deterministic, offline financial question answering."""

from __future__ import annotations

import re
from typing import Any

from .facts import (
    COMPANIES,
    FINANCIAL_QUERY_TERMS,
    METRICS,
    citation,
    load_snapshot,
    records_for_company,
)


def identify_metric(question: str) -> str | None:
    """Select a metric from whole-word financial phrases, preferring specificity."""
    text = re.sub(r"[\W_]+", " ", question.casefold())
    matches = [
        (len(term), key)
        for key, terms in FINANCIAL_QUERY_TERMS.items()
        for term in terms
        if re.search(rf"(?<!\w){re.escape(term)}(?!\w)", text)
    ]
    return max(matches)[1] if matches else None


def _format_money(value: float) -> str:
    amount = f"${abs(value):,.0f} million"
    return f"-{amount}" if value < 0 else amount


def answer_question(
    question: str, company: str, snapshot: dict[str, Any] | None = None
) -> dict[str, Any]:
    """Answer supported financial questions from the local SEC snapshot."""
    normalized_company = company.upper().strip()
    if normalized_company not in COMPANIES:
        raise ValueError(f"Unsupported company. Choose one of {', '.join(COMPANIES)}.")
    if not question.strip():
        raise ValueError("Question must not be empty.")
    if any(
        phrase in question.casefold()
        for phrase in ("why", "cause", "caused", "driver", "drove", "reason")
    ):
        return {
            "answer": (
                "I can't determine why a financial result changed from audited totals "
                "alone. The snapshot contains financial facts and filing citations, "
                "not causal narrative."
            ),
            "sources": [],
            "abstained": True,
        }

    snapshot = snapshot or load_snapshot()
    company_rows = sorted(
        records_for_company(snapshot, normalized_company),
        key=lambda row: row["fiscal_year"],
    )
    if not company_rows:
        raise RuntimeError(f"No filing facts are available for {normalized_company}.")

    requested_years = [int(year) for year in re.findall(r"\b20\d{2}\b", question)]
    latest = company_rows[-1]
    if requested_years:
        target_year = requested_years[-1]
        latest = next(
            (row for row in company_rows if row["fiscal_year"] == target_year), None
        )
        if latest is None:
            return {
                "answer": (
                    f"No audited financial facts for FY {target_year} are available "
                    f"for {normalized_company}."
                ),
                "sources": [],
                "abstained": True,
            }

    metric = identify_metric(question)
    if metric is None and any(
        phrase in question.casefold()
        for phrase in ("what changed", "how did", "results", "financial performance")
    ):
        return _answer_overview(company_rows, normalized_company, latest)
    if metric is None:
        return {
            "answer": (
                "I can't answer that from the available audited financial facts. "
                "Ask about revenue, operating income, net income, operating cash flow, "
                "or total assets."
            ),
            "sources": [],
            "abstained": True,
        }

    previous = next(
        (
            row
            for row in company_rows
            if row["fiscal_year"] == latest["fiscal_year"] - 1
            and metric in row["values"]
        ),
        None,
    )
    latest_value = latest["values"].get(metric)
    if latest_value is None:
        return {
            "answer": f"No {METRICS[metric]['label'].lower()} value is available in the snapshot.",
            "sources": [],
            "abstained": True,
        }
    if previous is None or previous["values"].get(metric) is None:
        change_sentence = "A comparable prior-year value is not available."
        sources = [citation(latest, metric)]
    else:
        previous_value = previous["values"][metric]
        change = latest_value - previous_value
        pct = _percent_change(previous_value, latest_value)
        pct_text = (
            f"{pct:+.1f}%" if pct is not None else "not meaningful from a zero base"
        )
        change_sentence = (
            f"That is a {pct_text} change ({_format_money(change)}) from "
            f"FY {previous['fiscal_year']} ({_format_money(previous_value)})."
        )
        sources = [citation(latest, metric), citation(previous, metric)]

    return {
        "answer": (
            f"{COMPANIES[normalized_company]['name']} reported "
            f"{_format_money(latest_value)} in {METRICS[metric]['label'].lower()} "
            f"for FY {latest['fiscal_year']} "
            f"(filed {latest['evidence'][metric]['filed']}). "
            f"{change_sentence}"
        ),
        "sources": sources,
        "abstained": False,
    }


def _percent_change(previous: float, current: float) -> float | None:
    if previous == 0:
        return None
    return (current - previous) / abs(previous) * 100


def _answer_overview(
    rows: list[dict[str, Any]], company: str, latest: dict[str, Any]
) -> dict[str, Any]:
    previous = next(
        (row for row in rows if row["fiscal_year"] == latest["fiscal_year"] - 1),
        None,
    )
    statements: list[str] = []
    sources: list[dict[str, Any]] = []
    for metric, definition in METRICS.items():
        value = latest["values"].get(metric)
        if value is None:
            continue
        sentence = f"{definition['label']}: {_format_money(value)}"
        if previous and previous["values"].get(metric) is not None:
            old = previous["values"][metric]
            pct = _percent_change(old, value)
            delta = f"{pct:+.1f}%" if pct is not None else "zero-base comparison"
            sentence += f" ({delta} vs FY {previous['fiscal_year']})"
        statements.append(sentence)
        sources.append(citation(latest, metric))
        if previous and previous["values"].get(metric) is not None:
            sources.append(citation(previous, metric))
    if not statements:
        raise RuntimeError(f"No audited financial values are available for {company}.")
    return {
        "answer": (
            f"{COMPANIES[company]['name']} FY {latest['fiscal_year']} results: "
            + "; ".join(statements)
            + "."
        ),
        "sources": sources,
        "abstained": False,
    }
