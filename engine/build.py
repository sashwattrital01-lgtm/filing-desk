"""Fetch SEC companyfacts, validate annual periods, and build the compact snapshot."""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx

from .evaluation import evaluate
from .facts import COMPANIES, METRICS, ROOT

SEC_BASE = "https://data.sec.gov"
ARCHIVE_BASE = "https://www.sec.gov/Archives/edgar/data"
RAW_DIR = ROOT / "data" / "raw"
OUTPUT = ROOT / "data" / "derived" / "financials.json"
EARLIEST_PERIOD = 2018
RETRIES = 4
TIMEOUT = httpx.Timeout(20.0, connect=10.0)
USER_AGENT = os.environ.get(
    "SEC_USER_AGENT",
    "",
)


def fetch_json(url: str, cache_path: Path, refresh: bool = False) -> dict[str, Any]:
    """Use a validated local response where possible; retry bounded SEC requests."""
    if cache_path.exists() and not refresh:
        with cache_path.open(encoding="utf-8") as file:
            data = json.load(file)
        if isinstance(data, dict):
            return data
        raise ValueError(f"Cached SEC response is not a JSON object: {cache_path}")
    if not re.search(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}", USER_AGENT):
        raise RuntimeError(
            "Set SEC_USER_AGENT to identify this project and include a valid "
            "contact email before requesting fresh SEC data."
        )

    headers = {
        "User-Agent": USER_AGENT,
        "Accept": "application/json",
        "Accept-Encoding": "gzip, deflate",
    }
    error: Exception | None = None
    for attempt in range(RETRIES):
        try:
            response = httpx.get(url, headers=headers, timeout=TIMEOUT)
            response.raise_for_status()
            data = response.json()
            if not isinstance(data, dict):
                raise TypeError(f"SEC returned a non-object JSON response: {url}")
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            temporary = cache_path.with_suffix(cache_path.suffix + ".part")
            temporary.write_text(
                json.dumps(data, separators=(",", ":"), allow_nan=False),
                encoding="utf-8",
            )
            temporary.replace(cache_path)
            time.sleep(0.12)
            return data
        except (httpx.HTTPError, json.JSONDecodeError, TypeError, ValueError) as exc:
            error = exc
            if attempt + 1 < RETRIES:
                time.sleep(min(2**attempt, 8))
    raise RuntimeError(f"SEC request failed after {RETRIES} attempts: {url}") from error


def _submission_docs(submissions: dict[str, Any]) -> dict[str, str]:
    recent = submissions.get("filings", {}).get("recent", {})
    accessions = recent.get("accessionNumber", [])
    docs = recent.get("primaryDocument", [])
    forms = recent.get("form", [])
    return {
        accession: document
        for accession, document, form in zip(accessions, docs, forms)
        if form == "10-K" and isinstance(document, str)
    }


def _facts_for_metric(
    company_facts: dict[str, Any], metric: str
) -> dict[int, dict[str, Any]]:
    aliases = METRICS[metric]["aliases"]
    us_gaap = company_facts.get("facts", {}).get("us-gaap", {})
    observations: dict[int, dict[str, Any]] = {}
    for alias in aliases:
        concept = us_gaap.get(alias)
        if not concept:
            continue
        for unit, entries in concept.get("units", {}).items():
            if unit != "USD":
                continue
            for entry in entries:
                if entry.get("form") != "10-K":
                    continue
                try:
                    year = int(entry["end"][:4])
                    value = float(entry["val"])
                except (KeyError, TypeError, ValueError):
                    continue
                try:
                    filing_fiscal_year = int(entry.get("fy", year))
                except (TypeError, ValueError):
                    continue
                if filing_fiscal_year != year:
                    continue
                if year < EARLIEST_PERIOD or not math.isfinite(value):
                    continue
                start = entry.get("start")
                if start:
                    duration_days = (
                        datetime.fromisoformat(entry["end"]).date()
                        - datetime.fromisoformat(start).date()
                    ).days
                    if not 300 <= duration_days <= 400:
                        continue
                accession = entry.get("accn")
                filed = entry.get("filed")
                if not accession or not filed:
                    continue
                candidate = {**entry, "value": value, "concept": alias}
                previous = observations.get(year)
                if previous is None or (
                    candidate["filed"],
                    candidate["concept"] != aliases[0],
                    candidate["accn"],
                ) < (
                    previous["filed"],
                    previous["concept"] != aliases[0],
                    previous["accn"],
                ):
                    observations[year] = candidate
    return observations


def _filing_url(cik: str, accession: str, primary_document: str) -> str:
    if not re.fullmatch(r"\d{10}-\d{2}-\d{6}", accession):
        raise ValueError(f"Invalid SEC accession number: {accession!r}")
    if not re.fullmatch(r"[A-Za-z0-9._-]+", primary_document) or primary_document in {
        ".",
        "..",
    }:
        raise ValueError(f"Unsafe SEC primary document name: {primary_document!r}")
    accession_path = accession.replace("-", "")
    return (
        f"{ARCHIVE_BASE}/{int(cik)}/{accession_path}/"
        f"{httpx.URL(primary_document).raw_path.decode('ascii')}"
    )


def extract_company(
    symbol: str, facts: dict[str, Any], submissions: dict[str, Any]
) -> list[dict[str, Any]]:
    company = COMPANIES[symbol]
    try:
        company_facts_cik = int(facts["cik"])
        submissions_cik = int(submissions["cik"])
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError(f"SEC CIK is missing or invalid for {symbol}.") from exc
    expected_cik = int(company["cik"])
    if company_facts_cik != expected_cik:
        raise ValueError(f"SEC companyfacts CIK mismatch for {symbol}.")
    if submissions_cik != expected_cik:
        raise ValueError(f"SEC submissions CIK mismatch for {symbol}.")
    docs = _submission_docs(submissions)
    by_metric = {metric: _facts_for_metric(facts, metric) for metric in METRICS}
    years = sorted(set.intersection(*(set(data) for data in by_metric.values())))
    rows = []
    for year in years:
        values = {
            metric: by_metric[metric][year]["value"] / 1_000_000 for metric in METRICS
        }
        evidence: dict[str, dict[str, str | int]] = {}
        for metric in METRICS:
            fact = by_metric[metric][year]
            accession = fact["accn"]
            primary_document = docs.get(accession)
            if primary_document is None:
                continue
            evidence[metric] = {
                "filed": fact["filed"],
                "url": _filing_url(company["cik"], accession, primary_document),
                "filing_fiscal_year": int(fact.get("fy", year)),
            }
        if len(evidence) != len(METRICS):
            continue
        filing = max(evidence.values(), key=lambda item: item["filed"])
        rows.append(
            {
                "company": symbol,
                "company_name": company["name"],
                "fiscal_year": year,
                "period_end": max(by_metric[metric][year]["end"] for metric in METRICS),
                "filed": filing["filed"],
                "filing_url": filing["url"],
                "values": values,
                "evidence": evidence,
            }
        )
    return rows


def build_snapshot(refresh: bool = False) -> dict[str, Any]:
    """Build and atomically replace a compact snapshot from SEC annual filings."""
    records: list[dict[str, Any]] = []
    for symbol, company in COMPANIES.items():
        cik = company["cik"]
        facts_url = f"{SEC_BASE}/api/xbrl/companyfacts/CIK{cik}.json"
        submissions_url = f"{SEC_BASE}/submissions/CIK{cik}.json"
        facts = fetch_json(facts_url, RAW_DIR / f"{symbol}_companyfacts.json", refresh)
        submissions = fetch_json(
            submissions_url, RAW_DIR / f"{symbol}_submissions.json", refresh
        )
        records.extend(extract_company(symbol, facts, submissions))
    if not records:
        raise ValueError("SEC responses contained no validated annual facts.")
    records.sort(key=lambda row: (row["company"], row["fiscal_year"]))
    companies = {row["company"] for row in records}
    if companies != set(COMPANIES):
        raise ValueError(
            f"Missing company facts for: {sorted(set(COMPANIES) - companies)}"
        )
    snapshot: dict[str, Any] = {
        "schema_version": 1,
        "source": "SEC EDGAR Company Facts XBRL and filing submissions",
        "built_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "earliest_period": min(row["fiscal_year"] for row in records),
        "latest_period": max(row["fiscal_year"] for row in records),
        "records": records,
    }
    snapshot["evaluation"] = evaluate(snapshot)
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    temporary = OUTPUT.with_suffix(".json.part")
    temporary.write_text(
        json.dumps(snapshot, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )
    temporary.replace(OUTPUT)
    return snapshot


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--refresh",
        action="store_true",
        help="refetch SEC responses ignoring local cache",
    )
    args = parser.parse_args(argv)
    snapshot = build_snapshot(refresh=args.refresh)
    print(
        f"Built {OUTPUT.relative_to(ROOT)}: {len(snapshot['records'])} annual "
        f"company-year records, FY {snapshot['earliest_period']}–"
        f"{snapshot['latest_period']}; evaluation "
        f"{snapshot['evaluation']['assistant_intent_accuracy']:.1%} vs "
        f"{snapshot['evaluation']['baseline_intent_accuracy']:.1%} baseline."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
