-- TP-28 app settings (infrastructure config — not domain events / not Evidence)

CREATE TABLE IF NOT EXISTS api_key_store (
    key_ref text PRIMARY KEY,
    -- Local-only secret storage. Application layer must never SELECT into logs/events.
    secret_value text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS model_route (
    role text NOT NULL,
    capability text NOT NULL DEFAULT '',
    provider text NOT NULL DEFAULT 'stub',
    model_id text NOT NULL DEFAULT 'stub-model:v1',
    endpoint text,
    api_key_ref text REFERENCES api_key_store (key_ref),
    PRIMARY KEY (role, capability)
);

CREATE TABLE IF NOT EXISTS planning_policy (
    id text PRIMARY KEY,
    exam_priority_hours numeric NOT NULL DEFAULT 48,
    homework_due_hours numeric NOT NULL DEFAULT 24
);

INSERT INTO planning_policy (id, exam_priority_hours, homework_due_hours)
VALUES ('default', 48, 24)
ON CONFLICT (id) DO NOTHING;

-- Seed conservative crawl_policy row if missing (table from 0001).
INSERT INTO crawl_policy (
    id, max_concurrent, request_interval_seconds, max_urls_per_run, enabled
) VALUES ('default', 1, 5.0, 20, true)
ON CONFLICT (id) DO NOTHING;
