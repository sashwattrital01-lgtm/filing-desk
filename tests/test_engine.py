from datetime import date

from fastapi import FastAPI
from fastapi.testclient import TestClient

from engine import analyze, catalog, custom_routes
from engine.evaluation import QUERIES, evaluate
from engine.facts import COMPANIES, METRICS, load_snapshot
from engine.qa import answer_question, identify_metric


def test_snapshot_contains_real_cited_filing_facts():
    snapshot = load_snapshot()
    assert {row["company"] for row in snapshot["records"]} == set(COMPANIES)
    identities = [(row["company"], row["fiscal_year"]) for row in snapshot["records"]]
    assert len(identities) == len(set(identities))
    for row in snapshot["records"]:
        assert row["fiscal_year"] >= 2018
        assert all(metric in row["values"] for metric in METRICS)
        assert all(value is not None for value in row["values"].values())
        assert 50_000 < row["values"]["revenue"] < 2_000_000
        assert all(
            source["url"].startswith("https://www.sec.gov/Archives/edgar/data/")
            for source in row["evidence"].values()
        )
        for source in row["evidence"].values():
            assert source["filing_fiscal_year"] == row["fiscal_year"]
            assert date.fromisoformat(source["filed"]) >= date.fromisoformat(
                row["period_end"]
            )
            assert int(source["filed"][:4]) <= row["fiscal_year"] + 1


def test_catalog_and_analysis_are_deterministic_and_input_sensitive():
    default = analyze({})
    assert len(default["metrics"]) == 4
    assert default == analyze({})
    assert default["rows"] and default["chart"]["points"]
    assert default["extra"]["question_answer_example"]["abstained"] is False
    changed = analyze({"metric": "net_income"})
    assert changed["rows"] and changed["chart"]["points"]
    assert changed["metrics"][0]["value"] != default["metrics"][0]["value"]
    assert len(catalog()["controls"]) == 3


def test_trend_metrics_and_chart_use_exact_adjacent_filing_facts():
    result = analyze({})
    latest = result["rows"][-1]
    previous = next(
        row for row in result["rows"] if row["fiscal year"] == latest["fiscal year"] - 1
    )
    current_value = latest["reported value"]
    prior_value = previous["reported value"]
    assert result["metrics"][0]["value"] == current_value
    assert (
        result["metrics"][1]["value"]
        == (current_value - prior_value) / abs(prior_value) * 100
    )
    assert result["metrics"][2]["value"] == current_value - prior_value
    assert result["chart"]["points"][-1]["a"] == current_value
    assert result["chart"]["points"][-1]["b"] == prior_value
    assert result["rows"][-1]["filing"] == latest["filing"]
    assert result["rows"][-1]["filing fiscal year"] == latest["fiscal year"]


def test_analysis_rejects_bad_controls():
    for params in (
        {"invalid": 1},
        {"company": "NOPE"},
        {"metric": "cash"},
        {"years": 0},
        {"years": True},
    ):
        try:
            analyze(params)
        except ValueError:
            pass
        else:
            raise AssertionError(f"Invalid parameter accepted: {params}")


def test_question_intent_handles_synonyms_and_abstains_when_unsupported():
    examples = {
        "sales": "revenue",
        "operating profit": "operating_income",
        "bottom line": "net_income",
        "cash generated from operations": "operating_cash_flow",
        "balance-sheet assets": "assets",
    }
    assert all(
        identify_metric(question) == metric for question, metric in examples.items()
    )
    response = answer_question("Who is the CEO?", "AAPL")
    assert response["abstained"] is True
    assert response["sources"] == []


def test_answer_has_computed_change_and_item_evidence():
    result = answer_question("How did sales change?", "AAPL")
    assert result["abstained"] is False
    assert len(result["sources"]) == 2
    assert all(source["section"].startswith("Item 8") for source in result["sources"])
    assert all(
        source["url"].startswith("https://www.sec.gov/") for source in result["sources"]
    )
    assert "change" in result["answer"]


def test_question_period_is_respected_and_unavailable_year_abstains():
    result = answer_question("How did revenue change in FY 2024?", "AAPL")
    assert "FY 2024" in result["answer"]
    assert result["sources"][0]["period"] == 2024
    unavailable = answer_question("What was 2010 revenue?", "AAPL")
    assert unavailable["abstained"] is True
    assert unavailable["sources"] == []


def test_unsupported_causal_question_does_not_claim_a_driver():
    result = answer_question("What caused revenue to rise?", "MSFT")
    assert result["abstained"] is True
    assert result["sources"] == []


def test_evaluation_beats_keyword_baseline_on_labeled_real_facts():
    snapshot = load_snapshot()
    assert len(QUERIES) == 15
    score = evaluate(snapshot)
    assert score["assistant_intent_accuracy"] == 1
    assert score["assistant_intent_accuracy"] > score["baseline_intent_accuracy"]
    assert score["question_evidence_coverage"] == 1


def test_ask_route_response_schema_and_validation():
    app = FastAPI()
    custom_routes(app)
    client = TestClient(app)
    response = client.post(
        "/api/v1/ask", json={"question": "What was Apple's revenue?", "company": "AAPL"}
    )
    assert response.status_code == 200
    assert set(response.json()) == {"answer", "sources", "abstained"}
    assert (
        client.post(
            "/api/v1/ask", json={"question": "Who is CEO?", "company": "BAD"}
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/v1/ask", json={"question": "Who is CEO?", "company": "AAPL"}
        ).json()["abstained"]
        is True
    )
