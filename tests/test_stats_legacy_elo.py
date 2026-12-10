"""Tests for the legacy (pre-Glicko) ELO baseline on the stats leaderboard."""

from pathlib import Path
from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import scoped_session, sessionmaker

from app.database import Base
from app.i18n import TRANSLATIONS
from app.models import ModelELO, Query, Translation
from app.services import stats_service

PROJECT_ROOT = Path(__file__).parents[1]


@pytest.fixture
def session(monkeypatch):
    """Point the stats service at an in-memory database shaped by each test."""
    engine = create_engine("sqlite:///:memory:")
    test_session = scoped_session(sessionmaker(bind=engine))
    Base.metadata.create_all(engine)
    monkeypatch.setattr(stats_service, "db_session", test_session)
    monkeypatch.setattr(
        stats_service,
        "get_config",
        lambda: SimpleNamespace(MODELS={"with-baseline": {}, "null-baseline": {}, "no-record": {}}),
    )
    stats_service.invalidate_caches()
    yield test_session
    test_session.remove()


def _seed_translation(session, model, index):
    query = Query(source_text=f"query {index}")
    session.add(query)
    session.flush()
    session.add(
        Translation(
            query_id=query.id,
            model=model,
            translation="ދިވެހި",
            system_prompt="prompt",
            position=1,
            cost=0.01,
            input_word_count=5,
        )
    )
    session.flush()


def _scores():
    return {row["model_name"]: row for row in stats_service.calculate_model_scores()}


def test_legacy_baseline_and_drift_are_exposed(session):
    _seed_translation(session, "with-baseline", 1)
    session.add(ModelELO(model="with-baseline", elo_rating=1600.0, rating_deviation=100.0, legacy_elo_rating=1512.0))
    session.flush()

    row = _scores()["with-baseline"]

    assert row["elo_rating"] == pytest.approx(1600.0)
    assert row["legacy_elo_rating"] == pytest.approx(1512.0)
    assert row["legacy_elo_delta"] == pytest.approx(88.0)


def test_null_baseline_reports_no_drift(session):
    _seed_translation(session, "null-baseline", 2)
    session.add(ModelELO(model="null-baseline", elo_rating=1540.0, rating_deviation=120.0, legacy_elo_rating=None))
    session.flush()

    row = _scores()["null-baseline"]

    assert row["legacy_elo_rating"] is None
    assert row["legacy_elo_delta"] is None


def test_model_without_rating_record_has_no_baseline(session):
    _seed_translation(session, "no-record", 3)

    row = _scores()["no-record"]

    assert row["elo_rating"] == pytest.approx(1500.0)
    assert row["legacy_elo_rating"] is None
    assert row["legacy_elo_delta"] is None


def test_stats_template_renders_baseline_only_when_present():
    template = (PROJECT_ROOT / "templates" / "stats.html").read_text()

    assert "{% if model.legacy_elo_rating is not none %}" in template
    assert "model.legacy_elo_delta" in template
    assert "_('legacy_elo')" in template
    assert "_('legacy_elo_help')" in template


def test_legacy_elo_labels_exist_in_every_locale():
    for lang in ("en", "dv"):
        assert "legacy_elo" in TRANSLATIONS[lang]
        assert "legacy_elo_help" in TRANSLATIONS[lang]
