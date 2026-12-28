"""Small held-out query set and a canonical-keyword retrieval baseline."""

from __future__ import annotations

from .facts import METRICS
from .qa import identify_metric

QUERIES = (
    ("AAPL", "How much did Apple's sales bring in?", "revenue"),
    ("MSFT", "What happened to the top line?", "revenue"),
    ("AMZN", "How did reported revenue change?", "revenue"),
    ("AAPL", "How much operating profit did Apple make?", "operating_income"),
    ("MSFT", "What was income from operations?", "operating_income"),
    ("AMZN", "How did operating income move?", "operating_income"),
    ("AAPL", "What happened to Apple's bottom line?", "net_income"),
    ("MSFT", "How much net profit was reported?", "net_income"),
    ("AMZN", "What was the latest net income?", "net_income"),
    ("AAPL", "How much cash was generated from operations?", "operating_cash_flow"),
    ("MSFT", "What was cash flow from operations?", "operating_cash_flow"),
    ("AMZN", "What was the operating cash flow?", "operating_cash_flow"),
    ("AAPL", "How did the asset base change?", "assets"),
    ("MSFT", "What were balance-sheet assets?", "assets"),
    ("AMZN", "What were total assets?", "assets"),
)


def _baseline_metric(question: str) -> str | None:
    """Reproduce a simple canonical-name keyword matcher."""
    canonical = {
        "revenue": ("revenue",),
        "operating_income": ("operating income",),
        "net_income": ("net income",),
        "operating_cash_flow": ("operating cash flow",),
        "assets": ("total assets",),
    }
    text = question.casefold()
    return next(
        (
            key
            for key, phrases in canonical.items()
            if any(phrase in text for phrase in phrases)
        ),
        None,
    )


def evaluate(snapshot: dict) -> dict:
    """Measure exact intent and local evidence coverage on labeled questions."""
    supported = {
        (row["company"], metric)
        for row in snapshot["records"]
        for metric in row["values"]
    }
    baseline_hits = 0
    assistant_hits = 0
    evidence_hits = 0
    for company, question, target in QUERIES:
        if target not in METRICS or not any(
            name == company and metric == target for name, metric in supported
        ):
            raise ValueError(f"No real filing evidence for {company}/{target}.")
        baseline_hits += _baseline_metric(question) == target
        assistant_hits += identify_metric(question) == target
        evidence_hits += (company, target) in supported
    total = len(QUERIES)
    assistant_accuracy = assistant_hits / total
    baseline_accuracy = baseline_hits / total
    return {
        "benchmark": "15 manually labeled financial questions; company/time held fixed",
        "query_count": total,
        "baseline": "canonical financial metric phrase matching",
        "baseline_intent_accuracy": round(baseline_accuracy, 4),
        "assistant": "phrase retrieval with financial synonyms and exact intent selection",
        "assistant_intent_accuracy": round(assistant_accuracy, 4),
        "accuracy_gain_percentage_points": round(
            (assistant_accuracy - baseline_accuracy) * 100, 2
        ),
        "question_evidence_coverage": round(evidence_hits / total, 4),
        "limitation": (
            "This small authored benchmark measures metric identification and fact "
            "availability, not open-ended narrative understanding or causal reasoning."
        ),
    }
