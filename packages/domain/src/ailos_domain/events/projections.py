"""Event → projection writers (DATABASE_SCHEMA §11)."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from uuid import UUID

import psycopg
from psycopg.types.json import Jsonb

from ailos_domain.events.envelope import EventEnvelope
from ailos_domain.forgetting.models import ALGORITHM_FSRS
from ailos_domain.mastery.models import ALGORITHM_BKT


def project_event(conn: psycopg.Connection, event: EventEnvelope) -> None:
    """Apply §11 mapping for a newly appended learning_event."""
    et = event.event_type
    if et.startswith("Goal"):
        _project_goal(conn, event)
    elif et == "EvidenceCreated":
        _project_evidence(conn, event)
    elif et == "MasteryUpdated":
        _project_mastery(conn, event)
    elif et.startswith("Mistake"):
        _project_mistake(conn, event)
    elif et == "EmotionStateUpdated":
        _project_emotion(conn, event)
    elif et == "ConstraintRecalculated":
        _project_twin_constraint(conn, event)
    elif et == "HomeworkCaptured":
        _project_homework(conn, event)
    elif et == "ContentPublished":
        _project_content_published(conn, event)
    elif et == "ExamScheduled":
        _project_exam(conn, event)


def _as_uuid(value: object | None) -> UUID | None:
    if value is None:
        return None
    if isinstance(value, UUID):
        return value
    return UUID(str(value))


def _as_dt(value: object | None) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value
    text = str(value).replace("Z", "+00:00")
    return datetime.fromisoformat(text)


def _project_goal(conn: psycopg.Connection, event: EventEnvelope) -> None:
    payload = dict(event.payload)
    goal_id = _as_uuid(payload.get("goal_id"))
    if goal_id is None:
        return
    state = str(payload.get("state") or "Draft")
    title = str(payload.get("title") or "")
    success_criteria = payload.get("success_criteria")
    if not isinstance(success_criteria, Mapping):
        success_criteria = {"text": success_criteria} if success_criteria else {}
    domain_ids = payload.get("domain_ids") or []
    profiles = payload.get("subject_target_profiles") or []
    now = event.occurred_at
    conn.execute(
        """
        INSERT INTO learning_goal (
            goal_id, student_id, title, state, success_criteria, deadline,
            domain_ids, time_policy_ref, target_school, reference_cutoff,
            subject_target_profiles, created_at, updated_at, last_event_id
        ) VALUES (
            %s, %s, %s, %s, %s, %s,
            %s, %s, %s, %s,
            %s, %s, %s, %s
        )
        ON CONFLICT (goal_id) DO UPDATE SET
            title = CASE WHEN EXCLUDED.title <> '' THEN EXCLUDED.title ELSE learning_goal.title END,
            state = EXCLUDED.state,
            success_criteria = CASE
                WHEN EXCLUDED.success_criteria <> '{}'::jsonb THEN EXCLUDED.success_criteria
                ELSE learning_goal.success_criteria
            END,
            domain_ids = CASE
                WHEN cardinality(EXCLUDED.domain_ids) > 0 THEN EXCLUDED.domain_ids
                ELSE learning_goal.domain_ids
            END,
            subject_target_profiles = CASE
                WHEN EXCLUDED.subject_target_profiles <> '[]'::jsonb
                    THEN EXCLUDED.subject_target_profiles
                ELSE learning_goal.subject_target_profiles
            END,
            updated_at = EXCLUDED.updated_at,
            last_event_id = EXCLUDED.last_event_id
        """,
        (
            goal_id,
            event.student_id,
            title,
            state,
            Jsonb(dict(success_criteria)),
            payload.get("deadline"),
            list(domain_ids),
            payload.get("time_policy_ref"),
            payload.get("target_school"),
            payload.get("reference_cutoff"),
            Jsonb(list(profiles) if isinstance(profiles, list) else profiles),
            now,
            now,
            event.event_id,
        ),
    )


def _project_evidence(conn: psycopg.Connection, event: EventEnvelope) -> None:
    raw = event.payload.get("evidence")
    if not isinstance(raw, Mapping):
        return
    conn.execute(
        """
        INSERT INTO evidence (
            evidence_id, student_id, event_ids, knowledge_point_ids, competency,
            type, polarity, weight, validity, confidence, status, algorithm, created_at
        ) VALUES (
            %s, %s, %s, %s, %s,
            %s, %s, %s, %s, %s, %s, %s, %s
        )
        ON CONFLICT (evidence_id) DO UPDATE SET
            status = EXCLUDED.status,
            validity = EXCLUDED.validity,
            confidence = EXCLUDED.confidence,
            weight = EXCLUDED.weight
        """,
        (
            _as_uuid(raw["evidence_id"]),
            _as_uuid(raw["student_id"]),
            [UUID(str(i)) for i in raw["event_ids"]],
            list(raw["knowledge_point_ids"]),
            raw["competency"],
            raw["type"],
            raw["polarity"],
            raw["weight"],
            Jsonb(dict(raw["validity"])),
            raw["confidence"],
            raw["status"],
            raw["algorithm"],
            _as_dt(raw["created_at"]) or event.occurred_at,
        ),
    )


def _project_mastery(conn: psycopg.Connection, event: EventEnvelope) -> None:
    state = event.payload.get("mastery_state")
    if not isinstance(state, Mapping):
        return
    student_id = _as_uuid(state.get("student_id")) or event.student_id
    kp = str(state["knowledge_point_id"])
    last_event_id = _as_uuid(state.get("last_event_id")) or event.event_id
    updated_at = _as_dt(state.get("updated_at")) or event.occurred_at
    conn.execute(
        """
        INSERT INTO mastery_state (
            student_id, knowledge_point_id, p_know,
            p_init, p_learn, p_slip, p_guess,
            retrievability, stability_days, difficulty, fsrs_due_at, last_rating,
            transfer_readiness, confidence_of_estimate, grain,
            algorithm_bkt, algorithm_fsrs, updated_at, last_event_id
        ) VALUES (
            %s, %s, %s,
            %s, %s, %s, %s,
            %s, %s, %s, %s, %s,
            %s, %s, %s,
            %s, %s, %s, %s
        )
        ON CONFLICT (student_id, knowledge_point_id) DO UPDATE SET
            p_know = EXCLUDED.p_know,
            p_init = EXCLUDED.p_init,
            p_learn = EXCLUDED.p_learn,
            p_slip = EXCLUDED.p_slip,
            p_guess = EXCLUDED.p_guess,
            retrievability = EXCLUDED.retrievability,
            stability_days = EXCLUDED.stability_days,
            difficulty = EXCLUDED.difficulty,
            fsrs_due_at = EXCLUDED.fsrs_due_at,
            last_rating = EXCLUDED.last_rating,
            transfer_readiness = EXCLUDED.transfer_readiness,
            confidence_of_estimate = EXCLUDED.confidence_of_estimate,
            grain = EXCLUDED.grain,
            algorithm_bkt = EXCLUDED.algorithm_bkt,
            algorithm_fsrs = EXCLUDED.algorithm_fsrs,
            updated_at = EXCLUDED.updated_at,
            last_event_id = EXCLUDED.last_event_id
        """,
        (
            student_id,
            kp,
            state["p_know"],
            state.get("p_init", 0.2),
            state.get("p_learn", 0.1),
            state.get("p_slip", 0.1),
            state.get("p_guess", 0.2),
            state.get("retrievability", 0.0),
            state.get("stability_days", 0.0),
            state.get("difficulty", 0.0),
            _as_dt(state.get("fsrs_due_at")),
            state.get("last_rating"),
            state.get("transfer_readiness", 0.0),
            state.get("confidence_of_estimate", 0.0),
            state.get("grain", "l4"),
            state.get("algorithm_bkt", ALGORITHM_BKT),
            state.get("algorithm_fsrs", ALGORITHM_FSRS),
            updated_at,
            last_event_id,
        ),
    )
    snap = event.payload.get("mastery_snapshot")
    if isinstance(snap, Mapping):
        snap_id = _as_uuid(snap.get("snapshot_id"))
        if snap_id is None:
            return
        conn.execute(
            """
            INSERT INTO mastery_snapshot (
                snapshot_id, taken_at, twin_version, student_id, knowledge_point_id,
                p_know, p_init, p_learn, p_slip, p_guess,
                retrievability, stability_days, difficulty, fsrs_due_at, last_rating,
                transfer_readiness, confidence_of_estimate, grain,
                algorithm_bkt, algorithm_fsrs, updated_at, last_event_id
            ) VALUES (
                %s, %s, %s, %s, %s,
                %s, %s, %s, %s, %s,
                %s, %s, %s, %s, %s,
                %s, %s, %s,
                %s, %s, %s, %s
            )
            ON CONFLICT (snapshot_id) DO NOTHING
            """,
            (
                snap_id,
                _as_dt(snap.get("taken_at")) or updated_at,
                snap.get("twin_version", "twin:v1"),
                _as_uuid(snap.get("student_id")) or student_id,
                snap.get("knowledge_point_id", kp),
                snap["p_know"],
                snap.get("p_init", 0.2),
                snap.get("p_learn", 0.1),
                snap.get("p_slip", 0.1),
                snap.get("p_guess", 0.2),
                snap.get("retrievability", 0.0),
                snap.get("stability_days") if snap.get("stability_days") is not None else 0.0,
                snap.get("difficulty") if snap.get("difficulty") is not None else 0.0,
                _as_dt(snap.get("fsrs_due_at")),
                snap.get("last_rating"),
                snap.get("transfer_readiness", 0.0),
                snap.get("confidence_of_estimate", 0.0),
                snap.get("grain", "l4"),
                snap.get("algorithm_bkt", ALGORITHM_BKT),
                snap.get("algorithm_fsrs", ALGORITHM_FSRS),
                _as_dt(snap.get("updated_at")) or updated_at,
                _as_uuid(snap.get("last_event_id")) or last_event_id,
            ),
        )


def _project_mistake(conn: psycopg.Connection, event: EventEnvelope) -> None:
    payload = dict(event.payload)
    mid = _as_uuid(payload.get("mistake_id") or payload.get("id"))
    if mid is None:
        return
    state = str(payload.get("to_state") or payload.get("state") or "Detected")
    conn.execute(
        """
        INSERT INTO mistake (
            id, student_id, source_attempt_id, image_ref, ocr_text,
            error_type, root_family, kp_ids, state, pattern_id, last_event_id,
            variant_question_id, ocr_confidence
        ) VALUES (
            %s, %s, %s, %s, %s,
            %s, %s, %s, %s, %s, %s,
            %s, %s
        )
        ON CONFLICT (id) DO UPDATE SET
            image_ref = COALESCE(EXCLUDED.image_ref, mistake.image_ref),
            ocr_text = COALESCE(EXCLUDED.ocr_text, mistake.ocr_text),
            error_type = COALESCE(EXCLUDED.error_type, mistake.error_type),
            root_family = COALESCE(EXCLUDED.root_family, mistake.root_family),
            kp_ids = COALESCE(EXCLUDED.kp_ids, mistake.kp_ids),
            state = EXCLUDED.state,
            pattern_id = COALESCE(EXCLUDED.pattern_id, mistake.pattern_id),
            last_event_id = EXCLUDED.last_event_id,
            variant_question_id = COALESCE(
                EXCLUDED.variant_question_id, mistake.variant_question_id
            ),
            ocr_confidence = COALESCE(EXCLUDED.ocr_confidence, mistake.ocr_confidence)
        """,
        (
            mid,
            event.student_id,
            _as_uuid(payload.get("source_attempt_id")),
            payload.get("image_ref"),
            payload.get("ocr_text"),
            payload.get("error_type"),
            payload.get("root_family"),
            list(payload["kp_ids"]) if payload.get("kp_ids") is not None else None,
            state,
            _as_uuid(payload.get("pattern_id")),
            event.event_id,
            _as_uuid(payload.get("variant_question_id")),
            payload.get("ocr_confidence"),
        ),
    )


def _project_emotion(conn: psycopg.Connection, event: EventEnvelope) -> None:
    dims = event.payload.get("dims")
    if not isinstance(dims, Mapping):
        return
    source = str(event.payload.get("source") or "rule")
    if source not in ("rule", "hybrid_commit"):
        # Iron rule: only rule service / hybrid_commit may write emotion_state.
        raise ValueError(f"emotion_state refuses source={source!r}")
    ai_proposal = event.payload.get("ai_proposal")
    conn.execute(
        """
        INSERT INTO emotion_state (
            student_id, confidence, frustration, anxiety, boredom, engagement,
            source, ai_proposal, updated_at, last_event_id
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (student_id) DO UPDATE SET
            confidence = EXCLUDED.confidence,
            frustration = EXCLUDED.frustration,
            anxiety = EXCLUDED.anxiety,
            boredom = EXCLUDED.boredom,
            engagement = EXCLUDED.engagement,
            source = EXCLUDED.source,
            ai_proposal = EXCLUDED.ai_proposal,
            updated_at = EXCLUDED.updated_at,
            last_event_id = EXCLUDED.last_event_id
        """,
        (
            event.student_id,
            dims["confidence"],
            dims["frustration"],
            dims["anxiety"],
            dims["boredom"],
            dims["engagement"],
            source,
            Jsonb(dict(ai_proposal)) if isinstance(ai_proposal, Mapping) else None,
            event.occurred_at,
            event.event_id,
        ),
    )


def _project_twin_constraint(conn: psycopg.Connection, event: EventEnvelope) -> None:
    payload = dict(event.payload)
    twin_version = str(payload.get("twin_version") or f"constraint:{event.event_id}")
    drum_id = None
    drum = payload.get("drum")
    if isinstance(drum, Mapping):
        drum_id = drum.get("constraint_id")
    elif payload.get("drum_constraint_id"):
        drum_id = payload.get("drum_constraint_id")
    conn.execute(
        """
        INSERT INTO twin_state (
            student_id, twin_version, goal_id, drum_constraint_id,
            taken_at, payload, rebuilt_from_event_id
        ) VALUES (%s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (student_id, twin_version) DO UPDATE SET
            drum_constraint_id = EXCLUDED.drum_constraint_id,
            taken_at = EXCLUDED.taken_at,
            payload = jsonb_set(
                COALESCE(twin_state.payload, '{}'::jsonb),
                '{constraint}',
                EXCLUDED.payload->'constraint',
                true
            ),
            rebuilt_from_event_id = EXCLUDED.rebuilt_from_event_id
        """,
        (
            event.student_id,
            twin_version,
            _as_uuid(payload.get("goal_id")),
            str(drum_id) if drum_id is not None else None,
            event.occurred_at,
            Jsonb({"constraint": payload}),
            event.event_id,
        ),
    )


def _project_homework(conn: psycopg.Connection, event: EventEnvelope) -> None:
    payload = dict(event.payload)
    hid = _as_uuid(payload.get("homework_id"))
    if hid is None:
        return
    conn.execute(
        """
        INSERT INTO homework_item (
            homework_id, student_id, due_at, subject, photo_refs,
            content_item_id, parsed, source_ref, status
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (homework_id) DO UPDATE SET
            due_at = EXCLUDED.due_at,
            subject = EXCLUDED.subject,
            photo_refs = EXCLUDED.photo_refs,
            content_item_id = EXCLUDED.content_item_id,
            parsed = EXCLUDED.parsed,
            status = EXCLUDED.status
        """,
        (
            hid,
            event.student_id,
            _as_dt(payload["due_at"]),
            payload["subject"],
            list(payload.get("photo_refs") or []),
            _as_uuid(payload.get("content_item_id")),
            bool(payload.get("parsed", False)),
            payload.get("source_ref") or str(hid),
            str(payload.get("status") or "open"),
        ),
    )


def _project_exam(conn: psycopg.Connection, event: EventEnvelope) -> None:
    payload = dict(event.payload)
    eid = _as_uuid(payload.get("exam_id"))
    if eid is None:
        return
    conn.execute(
        """
        INSERT INTO exam_schedule (
            exam_id, student_id, exam_type, at, subjects, weight
        ) VALUES (%s, %s, %s, %s, %s, %s)
        ON CONFLICT (exam_id) DO UPDATE SET
            exam_type = EXCLUDED.exam_type,
            at = EXCLUDED.at,
            subjects = EXCLUDED.subjects,
            weight = EXCLUDED.weight
        """,
        (
            eid,
            event.student_id,
            payload["exam_type"],
            _as_dt(payload["at"]),
            list(payload["subjects"]),
            payload["weight"],
        ),
    )


def _project_content_published(conn: psycopg.Connection, event: EventEnvelope) -> None:
    """Upsert minimal content_item/question rows from ContentPublished payload."""
    payload = dict(event.payload)
    item_id = _as_uuid(payload.get("content_item_id"))
    question_id = _as_uuid(payload.get("question_id"))
    if item_id is None:
        return
    fingerprint = str(payload.get("fingerprint") or f"evt:{event.event_id}")
    conn.execute(
        """
        INSERT INTO content_item (
            id, source_layer, source_url, collected_at, raw_refs, pipeline_status,
            fingerprint, l2_id, l4_id, incomplete_tag, subject, difficulty_est,
            quality_reviewer, created_at
        ) VALUES (
            %s, %s, %s, %s, %s, %s,
            %s, %s, %s, %s, %s, %s,
            %s, %s
        )
        ON CONFLICT (id) DO UPDATE SET
            pipeline_status = 'published',
            fingerprint = EXCLUDED.fingerprint,
            l2_id = COALESCE(EXCLUDED.l2_id, content_item.l2_id),
            source_url = COALESCE(EXCLUDED.source_url, content_item.source_url)
        """,
        (
            item_id,
            str(payload.get("source_layer") or "internet"),
            payload.get("source_url"),
            event.occurred_at,
            None,
            "published",
            fingerprint,
            payload.get("l2_id"),
            payload.get("l4_id"),
            bool(payload.get("incomplete_tag", False)),
            str(payload.get("subject") or "Mathematics"),
            payload.get("difficulty_est"),
            payload.get("quality_reviewer"),
            event.occurred_at,
        ),
    )
    if question_id is None:
        return
    spec = dict(payload.get("spec") or {})
    # Persist answer/explanation inside spec jsonb (no schema migration).
    if payload.get("answer") is not None and "answer" not in spec:
        spec["answer"] = payload.get("answer")
    if payload.get("explanation") is not None:
        spec["explanation"] = payload.get("explanation")
    conn.execute(
        """
        INSERT INTO question (
            id, content_item_id, stem, spec, competency,
            knowledge_point_ids, skill_ids, status
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (id) DO UPDATE SET
            status = 'published',
            stem = EXCLUDED.stem,
            spec = EXCLUDED.spec
        """,
        (
            question_id,
            item_id,
            str(payload.get("stem") or ""),
            Jsonb(spec),
            str(payload.get("competency") or "apply"),
            list(payload.get("knowledge_point_ids") or []),
            list(payload.get("skill_ids") or []),
            "published",
        ),
    )
