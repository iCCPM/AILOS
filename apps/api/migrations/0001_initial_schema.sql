-- TP-25: DATABASE_SCHEMA §1–§11 (+ §7 Mistake OCR columns from TP-22 closure).
-- Types use document natives (timestamptz / jsonb). Optional GIN indexes deferred.

-- §1 learning_event (append-only)
CREATE TABLE learning_event (
    event_id uuid PRIMARY KEY,
    event_type text NOT NULL,
    occurred_at timestamptz NOT NULL,
    student_id uuid NOT NULL,
    session_id uuid,
    task_id uuid,
    producer_context text NOT NULL,
    schema_version text NOT NULL,
    payload jsonb NOT NULL,
    content_refs jsonb,
    causation_id uuid,
    correlation_id uuid
);

CREATE INDEX learning_event_student_occurred_idx
    ON learning_event (student_id, occurred_at);
CREATE INDEX learning_event_session_idx ON learning_event (session_id);
CREATE INDEX learning_event_task_idx ON learning_event (task_id);
CREATE INDEX learning_event_student_idx ON learning_event (student_id);

CREATE OR REPLACE FUNCTION forbid_learning_event_mutation()
RETURNS trigger AS $$
BEGIN
    RAISE EXCEPTION 'learning_event is append-only; UPDATE/DELETE forbidden';
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER learning_event_no_update
    BEFORE UPDATE ON learning_event
    FOR EACH ROW EXECUTE FUNCTION forbid_learning_event_mutation();

CREATE TRIGGER learning_event_no_delete
    BEFORE DELETE ON learning_event
    FOR EACH ROW EXECUTE FUNCTION forbid_learning_event_mutation();

-- §2 KnowledgePoint + edges
CREATE TABLE knowledge_point (
    id text PRIMARY KEY,
    subject text NOT NULL,
    stage text NOT NULL,
    level smallint NOT NULL CHECK (level BETWEEN 1 AND 4),
    parent_id text,
    name text NOT NULL,
    description text NOT NULL,
    grade text NOT NULL,
    difficulty numeric(3, 2) NOT NULL,
    importance numeric(3, 2) NOT NULL,
    estimated_learning_time_min int NOT NULL,
    exam_weight numeric(4, 3),
    content_pack text,
    status text NOT NULL CHECK (status IN ('draft', 'published', 'deprecated')),
    bnup_ref jsonb,
    curriculum_ref text
);

CREATE INDEX knowledge_point_subject_stage_level_status_idx
    ON knowledge_point (subject, stage, level, status);
CREATE INDEX knowledge_point_parent_idx ON knowledge_point (parent_id);

CREATE TABLE knowledge_edge (
    from_id text NOT NULL,
    to_id text NOT NULL,
    type text NOT NULL,
    PRIMARY KEY (from_id, to_id, type)
);

-- §3 Skill + matrix
CREATE TABLE skill (
    skill_id text PRIMARY KEY,
    bloom_level text NOT NULL,
    description text NOT NULL,
    subject text
);

CREATE TABLE knowledge_point_skill (
    knowledge_point_id text NOT NULL,
    skill_id text NOT NULL,
    PRIMARY KEY (knowledge_point_id, skill_id)
);

-- §4 content_item / question
CREATE TABLE content_item (
    id uuid PRIMARY KEY,
    source_layer text NOT NULL,
    source_url text,
    collected_at timestamptz,
    raw_refs jsonb,
    pipeline_status text NOT NULL,
    fingerprint text NOT NULL,
    l2_id text,
    l4_id text,
    incomplete_tag boolean NOT NULL,
    subject text NOT NULL,
    difficulty_est numeric,
    quality_reviewer text,
    created_at timestamptz NOT NULL
);

CREATE UNIQUE INDEX content_item_fingerprint_uidx ON content_item (fingerprint);
CREATE INDEX content_item_subject_status_idx ON content_item (subject, pipeline_status);

CREATE TABLE question (
    id uuid PRIMARY KEY,
    content_item_id uuid NOT NULL REFERENCES content_item (id),
    stem text NOT NULL,
    spec jsonb NOT NULL,
    competency text NOT NULL,
    knowledge_point_ids text[] NOT NULL,
    skill_ids text[] NOT NULL,
    status text NOT NULL
);

CREATE INDEX question_content_item_idx ON question (content_item_id);

-- §4b crawl
CREATE TABLE site_source (
    id uuid PRIMARY KEY,
    name text NOT NULL,
    base_url text NOT NULL,
    enabled boolean NOT NULL,
    notes text,
    created_at timestamptz NOT NULL
);

CREATE INDEX site_source_base_url_idx ON site_source (base_url);

CREATE TABLE crawl_idle_window (
    id uuid PRIMARY KEY,
    start_local time NOT NULL,
    end_local time NOT NULL,
    label text,
    enabled boolean NOT NULL
);

CREATE TABLE crawl_policy (
    id text PRIMARY KEY,
    max_concurrent int NOT NULL DEFAULT 1,
    request_interval_seconds numeric NOT NULL DEFAULT 5.0,
    max_urls_per_run int NOT NULL DEFAULT 20,
    enabled boolean NOT NULL DEFAULT true
);

CREATE TABLE crawl_fetch_log (
    id uuid PRIMARY KEY,
    site_source_id uuid NOT NULL REFERENCES site_source (id),
    url text NOT NULL,
    started_at timestamptz NOT NULL,
    finished_at timestamptz NOT NULL,
    status text NOT NULL,
    detail text,
    content_item_id uuid
);

CREATE INDEX crawl_fetch_log_site_started_idx
    ON crawl_fetch_log (site_source_id, started_at);

-- §5 mastery
CREATE TABLE mastery_state (
    student_id uuid NOT NULL,
    knowledge_point_id text NOT NULL,
    p_know numeric(6, 5) NOT NULL,
    p_init numeric NOT NULL,
    p_learn numeric NOT NULL,
    p_slip numeric NOT NULL,
    p_guess numeric NOT NULL,
    retrievability numeric(6, 5) NOT NULL,
    stability_days numeric NOT NULL,
    difficulty numeric NOT NULL,
    fsrs_due_at timestamptz,
    last_rating smallint CHECK (last_rating IS NULL OR last_rating BETWEEN 1 AND 4),
    transfer_readiness numeric NOT NULL,
    confidence_of_estimate numeric NOT NULL,
    grain text NOT NULL CHECK (grain IN ('l4', 'l2_fallback')),
    algorithm_bkt text NOT NULL,
    algorithm_fsrs text NOT NULL,
    updated_at timestamptz NOT NULL,
    last_event_id uuid NOT NULL,
    PRIMARY KEY (student_id, knowledge_point_id)
);

CREATE TABLE mastery_snapshot (
    snapshot_id uuid PRIMARY KEY,
    taken_at timestamptz NOT NULL,
    twin_version text NOT NULL,
    student_id uuid NOT NULL,
    knowledge_point_id text NOT NULL,
    p_know numeric(6, 5) NOT NULL,
    p_init numeric NOT NULL,
    p_learn numeric NOT NULL,
    p_slip numeric NOT NULL,
    p_guess numeric NOT NULL,
    retrievability numeric(6, 5) NOT NULL,
    stability_days numeric NOT NULL,
    difficulty numeric NOT NULL,
    fsrs_due_at timestamptz,
    last_rating smallint,
    transfer_readiness numeric NOT NULL,
    confidence_of_estimate numeric NOT NULL,
    grain text NOT NULL,
    algorithm_bkt text NOT NULL,
    algorithm_fsrs text NOT NULL,
    updated_at timestamptz NOT NULL,
    last_event_id uuid NOT NULL
);

CREATE TABLE mastery_competency (
    student_id uuid NOT NULL,
    knowledge_point_id text NOT NULL,
    bloom_level text NOT NULL,
    value numeric NOT NULL,
    PRIMARY KEY (student_id, knowledge_point_id, bloom_level)
);

-- §6 evidence
CREATE TABLE evidence (
    evidence_id uuid PRIMARY KEY,
    student_id uuid NOT NULL,
    event_ids uuid[] NOT NULL,
    knowledge_point_ids text[] NOT NULL,
    competency text NOT NULL,
    type text NOT NULL,
    polarity text NOT NULL,
    weight numeric NOT NULL,
    validity jsonb NOT NULL,
    confidence numeric NOT NULL,
    status text NOT NULL,
    algorithm text NOT NULL,
    created_at timestamptz NOT NULL
);

CREATE INDEX evidence_student_status_created_idx
    ON evidence (student_id, status, created_at);

-- §7 mistake (+ TP-22 closure columns)
CREATE TABLE mistake (
    id uuid PRIMARY KEY,
    student_id uuid NOT NULL,
    source_attempt_id uuid,
    image_ref text,
    ocr_text text,
    error_type text,
    root_family text,
    kp_ids text[],
    state text NOT NULL,
    pattern_id uuid,
    last_event_id uuid NOT NULL,
    variant_question_id uuid,
    ocr_confidence numeric
);

CREATE INDEX mistake_student_idx ON mistake (student_id);

-- §8 twin / emotion
CREATE TABLE twin_state (
    student_id uuid NOT NULL,
    twin_version text NOT NULL,
    goal_id uuid,
    drum_constraint_id text,
    taken_at timestamptz NOT NULL,
    payload jsonb NOT NULL,
    rebuilt_from_event_id uuid NOT NULL,
    PRIMARY KEY (student_id, twin_version)
);

CREATE TABLE emotion_state (
    student_id uuid PRIMARY KEY,
    confidence numeric(3, 2) NOT NULL,
    frustration numeric(3, 2) NOT NULL,
    anxiety numeric(3, 2) NOT NULL,
    boredom numeric(3, 2) NOT NULL,
    engagement numeric(3, 2) NOT NULL,
    source text NOT NULL CHECK (source IN ('rule', 'hybrid_commit')),
    ai_proposal jsonb,
    updated_at timestamptz NOT NULL,
    last_event_id uuid NOT NULL
);

-- §9 student_profile
CREATE TABLE student_profile (
    student_id uuid PRIMARY KEY,
    enabled_subjects text[] NOT NULL,
    target_exam text NOT NULL,
    stage text NOT NULL,
    content_packs_enabled text[] NOT NULL
);

-- §9b learning_goal / learning_objective
CREATE TABLE learning_goal (
    goal_id uuid PRIMARY KEY,
    student_id uuid NOT NULL,
    title text NOT NULL,
    state text NOT NULL CHECK (
        state IN ('Draft', 'Active', 'Paused', 'AtRisk', 'Achieved', 'Abandoned')
    ),
    success_criteria jsonb NOT NULL,
    deadline date,
    domain_ids text[] NOT NULL,
    time_policy_ref text,
    target_school text,
    reference_cutoff numeric,
    subject_target_profiles jsonb NOT NULL,
    created_at timestamptz NOT NULL,
    updated_at timestamptz NOT NULL,
    last_event_id uuid NOT NULL
);

CREATE INDEX learning_goal_student_idx ON learning_goal (student_id);

CREATE TABLE learning_objective (
    objective_id uuid PRIMARY KEY,
    goal_id uuid NOT NULL REFERENCES learning_goal (goal_id),
    knowledge_point_ids text[] NOT NULL,
    competency_targets jsonb NOT NULL,
    mastery_threshold numeric(4, 3) NOT NULL
);

CREATE INDEX learning_objective_goal_idx ON learning_objective (goal_id);

-- §10 school
CREATE TABLE school_calendar (
    id uuid PRIMARY KEY,
    student_id uuid,
    year int NOT NULL,
    region text NOT NULL,
    days jsonb NOT NULL DEFAULT '[]'::jsonb
);

CREATE TABLE semester (
    id uuid PRIMARY KEY,
    student_id uuid,
    start_date date NOT NULL,
    end_date date NOT NULL,
    name text NOT NULL
);

CREATE TABLE class_schedule (
    id uuid PRIMARY KEY,
    student_id uuid,
    weekday smallint NOT NULL CHECK (weekday BETWEEN 0 AND 6),
    period text NOT NULL,
    subject text NOT NULL,
    duration_min int NOT NULL
);

CREATE TABLE teaching_progress (
    id uuid PRIMARY KEY,
    student_id uuid,
    subject text NOT NULL,
    l2_id text,
    l3_id text,
    as_of timestamptz NOT NULL
);

CREATE TABLE exam_schedule (
    exam_id uuid PRIMARY KEY,
    student_id uuid NOT NULL,
    exam_type text NOT NULL,
    at timestamptz NOT NULL,
    subjects text[] NOT NULL,
    weight numeric NOT NULL
);

CREATE INDEX exam_schedule_student_idx ON exam_schedule (student_id);

CREATE TABLE homework_item (
    homework_id uuid PRIMARY KEY,
    student_id uuid NOT NULL,
    due_at timestamptz NOT NULL,
    subject text NOT NULL,
    photo_refs text[] NOT NULL DEFAULT '{}',
    content_item_id uuid,
    parsed boolean NOT NULL DEFAULT false,
    source_ref text,
    status text NOT NULL
);

CREATE INDEX homework_item_student_idx ON homework_item (student_id);
