"""Compact SEC XBRL facts and citation helpers."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT = ROOT / "data" / "derived" / "financials.json"

COMPANIES = {
    "AAPL": {"name": "Apple Inc.", "cik": "0000320193"},
    "MSFT": {"name": "Microsoft Corporation", "cik": "0000789019"},
    "AMZN": {"name": "Amazon.com, Inc.", "cik": "0001018724"},
}

METRICS = {
    "revenue": {
        "label": "Revenue",
        "unit": "USD millions",
        "section": "Item 8 — Consolidated Statements of Operations",
        "aliases": (
            "RevenueFromContractWithCustomerExcludingAssessedTax",
            "Revenues",
            "SalesRevenueNet",
        ),
    },
    "operating_income": {
        "label": "Operating income",
        "unit": "USD millions",
        "section": "Item 8 — Consolidated Statements of Operations",
        "aliases": ("OperatingIncomeLoss",),
    },
    "net_income": {
        "label": "Net income",
        "unit": "USD millions",
        "section": "Item 8 — Consolidated Statements of Operations",
        "aliases": ("NetIncomeLoss",),
    },
    "operating_cash_flow": {
        "label": "Operating cash flow",
        "unit": "USD millions",
        "section": "Item 8 — Consolidated Statements of Cash Flows",
        "aliases": (
            "NetCashProvidedByUsedInOperatingActivities",
            "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations",
        ),
    },
    "assets": {
        "label": "Total assets",
        "unit": "USD millions",
        "section": "Item 8 — Consolidated Balance Sheets",
        "aliases": ("Assets",),
    },
}

FINANCIAL_QUERY_TERMS = {
    "revenue": (
        "revenue",
        "revenues",
        "sales",
        "top line",
        "turnover",
    ),
    "operating_income": (
        "operating income",
        "operating profit",
        "income from operations",
        "operating earnings",
    ),
    "net_income": (
        "net income",
        "net profit",
        "bottom line",
        "profit after tax",
        "earnings after tax",
    ),
    "operating_cash_flow": (
        "operating cash flow",
        "cash flow from operations",
        "cash generated from operations",
        "cash was generated from operations",
        "cash from operating activities",
    ),
    "assets": (
        "total assets",
        "asset base",
        "balance sheet assets",
    ),
}


def load_snapshot(path: Path = SNAPSHOT) -> dict[str, Any]:
    """Load the small checked-in snapshot, with a clear error if it is absent."""
    try:
        with path.open(encoding="utf-8") as file:
            snapshot = json.load(file)
    except FileNotFoundError as exc:
        raise RuntimeError(
            "The derived filing snapshot is missing; run `uv run python -m engine.build`."
        ) from exc
    if snapshot.get("schema_version") != 1 or not snapshot.get("records"):
        raise ValueError(f"Invalid SEC derived snapshot: {path}")
    return snapshot


def records_for_company(snapshot: dict[str, Any], company: str) -> list[dict[str, Any]]:
    return [row for row in snapshot["records"] if row["company"] == company.upper()]


def citation(row: dict[str, Any], metric: str) -> dict[str, Any]:
    """Return a concise evidence record; never include copied filing text."""
    source = row["evidence"][metric]
    return {
        "company": row["company"],
        "filing_date": source["filed"],
        "filing_fiscal_year": source["filing_fiscal_year"],
        "form": "10-K",
        "period": row["fiscal_year"],
        "section": METRICS[metric]["section"],
        "metric": METRICS[metric]["label"],
        "value": row["values"][metric],
        "unit": METRICS[metric]["unit"],
        "url": source["url"],
    }
