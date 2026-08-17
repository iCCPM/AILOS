"""TP-25: Postgres schema migrate + persistent EventStore + golden mastery replay."""

from __future__ import annotations

import os
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import psycopg
import pytest
from ailos_domain.events import (
    EventEnvelope,
    EventMutationError,
    PostgresEventStore,
    replay,
    replay_twice_consistent,
)
from ailos_domain.fixtures import STUDENT_A_ID
from ailos_domain.mastery import DEFAULT_BKT_PARAMS, bkt_update, take_snapshot
from ailos_domain.mastery.models import ALGORITHM_BKT, BktSkillKey, BktSkillState
from ailos_domain.mastery.snapshot import TWIN_VERSION_P1
from ailos_domain.testing.pg_guard import guarded_drop_schema_public

# Corbett–Anderson golden vector (DATA_EVIDENCE / TP-09).
_GOLDEN_OBS = (True, True, True, False, True, True)
_GOLDEN_P_KNOW = (
    0.5764705882352941,
    0.8736842105263158,
    0.9719844357976654,
    0.831359791802212,
    0.9611801707353602,
    0.9919943169533928,
)

_KP = "ALG-QUAD-L4-formula"


def _dsn() -> str | None:
    return os.environ.get("AILOS_DATABASE_URL", "").strip() or None


pytestmark = pytest.mark.skipif(
    _dsn() is None,
    reason="AILOS_DATABASE_URL required for TP-25 Postgres tests",
)


@pytest.fixture()
def dsn() -> str:
    url = _dsn()
    assert url is not None
    return url


@pytest.fixture()
def migrated_dsn(dsn: str) -> str:
    from ailos_api.db import apply_migrations

    apply_migrations(dsn)
    return dsn


@pytest.fixture()
def pg_store(migrated_dsn: str):
    """Isolated schema via transaction rollback after each test."""
    conn = psycopg.connect(migrated_dsn, autocommit=True)
    guarded_drop_schema_public(conn)
    conn.execute("CREATE SCHEMA public")
    conn.close()
    from ailos_api.db import apply_migrations

    apply_migrations(migrated_dsn)
    store = PostgresEventStore(migrated_dsn)
    try:
        yield store
    finally:
        store.close()


def test_migrate_idempotent_twice(dsn: str) -> None:
    from ailos_api.db import apply_migrations

    conn = psycopg.connect(dsn, autocommit=True)
    guarded_drop_schema_public(conn)
    conn.execute("CREATE SCHEMA public")
    conn.close()

    first = apply_migrations(dsn)
    second = apply_migrations(dsn)
    assert first == [
        "0001_initial_schema",
        "0002_app_settings",
        "0003_crawl_trigger_source",
        "0004_model_profiles",
        "0005_site_source_smart_extract",
    ]
    assert second == []

    with psycopg.connect(dsn) as c:
        versions = [
            r[0]
            for r in c.execute(
                "SELECT version FROM schema_migrations ORDER BY version"
            ).fetchall()
        ]
    assert versions == [
        "0001_initial_schema",
        "0002_app_settings",
        "0003_crawl_trigger_source",
        "0004_model_profiles",
        "0005_site_source_smart_extract",
    ]


def test_schema_has_no_mastery_percent_column(pg_store: PostgresEventStore) -> None:
    del pg_store  # connection ensures migrated DB
    dsn = _dsn()
    assert dsn
    with psycopg.connect(dsn) as conn:
        rows = conn.execute(
            """
            SELECT table_name, column_name
            FROM information_schema.columns
            WHERE table_schema = 'public' AND column_name = 'mastery_percent'
            """
        ).fetchall()
    assert rows == []


def test_learning_event_replay_columns_present(pg_store: PostgresEventStore) -> None:
    causation = uuid4()
    correlation = uuid4()
    event = EventEnvelope.create(
        event_type="GoalCreated",
        student_id=STUDENT_A_ID,
        producer_context="tp25-test",
        payload={"goal_id": str(uuid4()), "state": "Draft", "title": "t"},
        causation_id=causation,
        correlation_id=correlation,
        schema_version="1",
        occurred_at=datetime(2026, 8, 16, 12, 0, tzinfo=UTC),
    )
    assert pg_store.append(event) is True
    loaded = pg_store.get(event.event_id)
    assert loaded is not None
    assert loaded.causation_id == causation
    assert loaded.correlation_id == correlation
    assert loaded.producer_context == "tp25-test"
    assert loaded.schema_version == "1"
    assert replay_twice_consistent(pg_store, STUDENT_A_ID)


def test_learning_event_update_forbidden_at_store_and_db(
    pg_store: PostgresEventStore,
) -> None:
    with pytest.raises(EventMutationError):
        pg_store.update()
    event = EventEnvelope.create(
        event_type="TaskCompleted",
        student_id=STUDENT_A_ID,
        producer_context="tp25",
        payload={},
        occurred_at=datetime(2026, 8, 16, 12, 0, tzinfo=UTC),
    )
    pg_store.append(event)
    with psycopg.connect(_dsn()) as conn:
        with pytest.raises(psycopg.errors.RaiseException):
            conn.execute(
                "UPDATE learning_event SET event_type = 'X' WHERE event_id = %s",
                (event.event_id,),
            )


def test_postgres_mastery_golden_vector_replay(pg_store: PostgresEventStore) -> None:
    """§12: mastery_state replay matches DATA_EVIDENCE golden p_know on Postgres."""
    p = DEFAULT_BKT_PARAMS.p_init
    state = BktSkillState(
        key=BktSkillKey(
            student_id=STUDENT_A_ID,
            knowledge_point_id=_KP,
            grain="l4",
        ),
        p_know=p,
        params=DEFAULT_BKT_PARAMS,
        algorithm_bkt=ALGORITHM_BKT,
        observation_count=0,
        confidence_of_estimate=0.0,
        transfer_readiness=0.0,
        updated_at=datetime(2026, 8, 16, 12, 0, tzinfo=UTC),
        last_event_id=None,
    )
    got: list[float] = []
    for i, obs in enumerate(_GOLDEN_OBS):
        p = bkt_update(p, observed_correct=obs, params=DEFAULT_BKT_PARAMS)
        got.append(p)
        state = BktSkillState(
            key=state.key,
            p_know=p,
            params=state.params,
            algorithm_bkt=ALGORITHM_BKT,
            observation_count=i + 1,
            confidence_of_estimate=min(1.0, (i + 1) / 10.0),
            transfer_readiness=0.0,
            updated_at=datetime(2026, 8, 16, 12, i + 1, tzinfo=UTC),
            last_event_id=uuid4(),
        )
        snap = take_snapshot(state, twin_version=TWIN_VERSION_P1)
        event = EventEnvelope.create(
            event_type="MasteryUpdated",
            student_id=STUDENT_A_ID,
            producer_context="mastery:bkt:v1",
            payload={
                "mastery_state": {
                    "student_id": str(STUDENT_A_ID),
                    "knowledge_point_id": _KP,
                    "p_know": state.p_know,
                    "p_init": state.params.p_init,
                    "p_learn": state.params.p_learn,
                    "p_slip": state.params.p_slip,
                    "p_guess": state.params.p_guess,
                    "retrievability": 0.0,
                    "stability_days": 0.0,
                    "difficulty": 0.0,
                    "transfer_readiness": state.transfer_readiness,
                    "confidence_of_estimate": state.confidence_of_estimate,
                    "grain": "l4",
                    "algorithm_bkt": ALGORITHM_BKT,
                    "algorithm_fsrs": snap.algorithm_fsrs,
                    "updated_at": state.updated_at.isoformat(),
                    "last_event_id": str(state.last_event_id),
                },
                "mastery_snapshot": snap.to_dict(),
            },
            event_id=state.last_event_id,
            occurred_at=state.updated_at,
            causation_id=state.last_event_id,
            correlation_id=state.last_event_id,
        )
        assert pg_store.append(event) is True

    for expected, actual in zip(_GOLDEN_P_KNOW, got, strict=True):
        assert actual == pytest.approx(expected, abs=1e-12)

    final = pg_store.fetch_mastery_p_know(
        student_id=STUDENT_A_ID, knowledge_point_id=_KP
    )
    # SCHEMA §5 stores p_know as numeric(6,5) — compare at column precision.
    assert final == pytest.approx(_GOLDEN_P_KNOW[-1], abs=5e-6)
    assert replay_twice_consistent(pg_store, STUDENT_A_ID)
    first = replay(pg_store, STUDENT_A_ID)
    second = replay(pg_store, STUDENT_A_ID)
    assert first.fingerprint() == second.fingerprint()
    assert first.applied_count == len(_GOLDEN_OBS)


def test_mistake_ocr_columns_exist(pg_store: PostgresEventStore) -> None:
    del pg_store
    with psycopg.connect(_dsn()) as conn:
        cols = {
            r[0]
            for r in conn.execute(
                """
                SELECT column_name FROM information_schema.columns
                WHERE table_schema = 'public' AND table_name = 'mistake'
                """
            ).fetchall()
        }
    assert "variant_question_id" in cols
    assert "ocr_confidence" in cols


def test_static_sql_has_no_mastery_percent() -> None:
    root = Path(__file__).resolve().parents[1] / "migrations"
    for path in root.glob("*.sql"):
        text = path.read_text(encoding="utf-8")
        assert "mastery_percent" not in text, path
