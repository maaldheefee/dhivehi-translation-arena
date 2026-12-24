"""Tests for the query difficulty distribution shown on the stats dashboard."""

import json

import pytest
from flask import Flask
from sqlalchemy import create_engine
from sqlalchemy.orm import scoped_session, sessionmaker

from app.blueprints import stats as stats_module
from app.database import Base
from app.models import Query, Translation
from app.services import stats_service


@pytest.fixture
def session():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine)
    db = scoped_session(factory)
    yield db
    db.remove()


@pytest.fixture(autouse=True)
def clear_stats_caches():
    stats_service.invalidate_caches()
    yield
    stats_service.invalidate_caches()


def _seed_queries(session, texts):
    session.add_all([Query(source_text=text) for text in texts])
    session.commit()
    return {str(query.source_text): int(query.id) for query in session.query(Query).all()}


def test_distribution_counts_each_tier_for_predefined_queries(session, monkeypatch):
    ids = _seed_queries(session, ["easy query", "medium query", "hard query", "unrated query"])
    monkeypatch.setattr(stats_service, "db_session", session)
    monkeypatch.setattr(stats_service, "PREDEFINED_QUERIES", list(ids))
    tiers = {
        "easy query": "easy",
        "medium query": "medium",
        "hard query": "hard",
        "unrated query": "unknown",
    }
    monkeypatch.setattr(
        stats_service,
        "get_query_difficulty",
        lambda: {ids[text]: tier for text, tier in tiers.items()},
    )

    breakdown = stats_service.calculate_query_difficulty_distribution()

    assert breakdown["total"] == 4
    assert [(group["tier"], group["count"]) for group in breakdown["groups"]] == [
        ("easy", 1),
        ("medium", 1),
        ("hard", 1),
        ("unknown", 1),
    ]
    assert [entry["source_text"] for entry in breakdown["groups"][0]["queries"]] == ["easy query"]


def test_distribution_ignores_ad_hoc_queries_and_defaults_missing_tiers_to_unknown(session, monkeypatch):
    ids = _seed_queries(session, ["predefined query", "one-off text"])
    monkeypatch.setattr(stats_service, "db_session", session)
    monkeypatch.setattr(stats_service, "PREDEFINED_QUERIES", ["predefined query"])
    monkeypatch.setattr(stats_service, "get_query_difficulty", dict)

    breakdown = stats_service.calculate_query_difficulty_distribution()

    assert breakdown["total"] == 1
    unknown = next(group for group in breakdown["groups"] if group["tier"] == "unknown")
    assert [entry["query_id"] for entry in unknown["queries"]] == [ids["predefined query"]]


def test_distribution_accounts_for_every_stored_predefined_query_once(session, monkeypatch):
    texts = ["first", "second", "third"]
    ids = _seed_queries(session, texts)
    monkeypatch.setattr(stats_service, "db_session", session)
    monkeypatch.setattr(stats_service, "PREDEFINED_QUERIES", texts)
    # An unexpected tier value must not drop the query from the totals.
    monkeypatch.setattr(
        stats_service,
        "get_query_difficulty",
        lambda: {ids["first"]: "easy", ids["second"]: "bogus"},
    )

    breakdown = stats_service.calculate_query_difficulty_distribution()

    listed = [entry["query_id"] for group in breakdown["groups"] for entry in group["queries"]]
    assert sorted(listed) == sorted(ids.values())
    assert len(listed) == len(set(listed)) == breakdown["total"] == 3


def test_stats_route_passes_query_difficulty_breakdown(monkeypatch):
    app = Flask(__name__)
    app.config["SECRET_KEY"] = "test"
    app.register_blueprint(stats_module.stats_bp, url_prefix="/stats")

    breakdown = {"total": 2, "groups": [{"tier": "easy", "count": 2, "queries": []}]}
    captured = {}

    monkeypatch.setattr(stats_module, "calculate_model_scores", list)
    monkeypatch.setattr(stats_module, "calculate_base_model_groups", list)
    monkeypatch.setattr(
        stats_module,
        "calculate_global_stats",
        lambda: {"total_generations": 0, "total_cost": 0.0},
    )
    monkeypatch.setattr(stats_module, "get_monthly_spending_stats", lambda: {"labels": [], "data": []})
    monkeypatch.setattr(stats_module, "get_cost_breakdown", list)
    monkeypatch.setattr(stats_module, "calculate_query_difficulty_distribution", lambda: breakdown)
    monkeypatch.setattr(
        stats_module,
        "render_template",
        lambda _name, **context: captured.update(context) or json.dumps({"ok": True}),
    )

    with app.test_client() as client:
        with client.session_transaction() as flask_session:
            flask_session["username"] = "tester"
        response = client.get("/stats/")

    assert response.status_code == 200
    assert captured["query_difficulty"] == breakdown


def test_cost_breakdown_aggregates_cost_and_estimated_words(session, monkeypatch):
    """get_cost_breakdown groups per-model cost, counts, and estimated source words."""
    monkeypatch.setattr(stats_service, "db_session", session)
    words = Query(source_text="one two three")
    empty = Query(source_text="")
    session.add_all([words, empty])
    session.flush()
    session.add_all(
        [
            Translation(query_id=words.id, model="model-a", translation="x", system_prompt="p", position=1, cost=0.5),
            Translation(query_id=empty.id, model="model-a", translation="x", system_prompt="p", position=2, cost=0.25),
            Translation(
                query_id=words.id,
                model="model-b",
                translation="x",
                system_prompt="p",
                position=1,
                cost=2.0,
                input_word_count=7,
            ),
        ]
    )
    session.commit()

    breakdown = {row["model_name"]: row for row in stats_service.get_cost_breakdown()}

    # model-a has no stored word count, so the SQLite expression counts the query text: "one two three" is 3 words.
    assert breakdown["model-a"]["total_generations"] == 2
    assert breakdown["model-a"]["total_cost"] == pytest.approx(0.75)
    assert breakdown["model-a"]["source_word_count"] == 3
    # A stored input_word_count takes priority over the text estimate.
    assert breakdown["model-b"]["source_word_count"] == 7
    assert breakdown["model-b"]["projected_cost_100k"] == pytest.approx(2.0 / 7 * 100000)
