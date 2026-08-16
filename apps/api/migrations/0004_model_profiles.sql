-- TP-32 model profiles: reusable LLM configs; routes bind via profile_ref.

CREATE TABLE IF NOT EXISTS model_profile (
    profile_id text PRIMARY KEY,
    display_name text NOT NULL,
    provider text NOT NULL DEFAULT 'stub',
    model_id text NOT NULL DEFAULT 'stub-model:v1',
    endpoint text,
    api_key_ref text REFERENCES api_key_store (key_ref)
);

-- Seed shared stub profile (idempotent).
INSERT INTO model_profile (profile_id, display_name, provider, model_id, endpoint, api_key_ref)
VALUES ('profile-stub-default', '本地 Stub', 'stub', 'stub-model:v1', NULL, NULL)
ON CONFLICT (profile_id) DO NOTHING;

ALTER TABLE model_route
    ADD COLUMN IF NOT EXISTS profile_ref text REFERENCES model_profile (profile_id);

-- Convert existing model_route rows into same-named profiles and backfill refs.
-- Dialogue routes (empty capability) use the role name as display_name (e.g. Teacher).
INSERT INTO model_profile (
    profile_id, display_name, provider, model_id, endpoint, api_key_ref
)
SELECT
    'mig-' || substr(md5(role || '|' || capability), 1, 16) AS profile_id,
    CASE
        WHEN capability = '' THEN role
        ELSE role || ' · ' || capability
    END AS display_name,
    provider,
    model_id,
    endpoint,
    api_key_ref
FROM model_route
WHERE COALESCE(profile_ref, '') = ''
  AND NOT (
      provider = 'stub'
      AND model_id = 'stub-model:v1'
      AND endpoint IS NULL
      AND api_key_ref IS NULL
  )
ON CONFLICT (profile_id) DO NOTHING;

UPDATE model_route AS mr
SET profile_ref = 'mig-' || substr(md5(mr.role || '|' || mr.capability), 1, 16)
WHERE COALESCE(mr.profile_ref, '') = ''
  AND EXISTS (
      SELECT 1
      FROM model_profile mp
      WHERE mp.profile_id = 'mig-' || substr(md5(mr.role || '|' || mr.capability), 1, 16)
  );

-- Remaining rows without a profile (pure stub seeds) → shared stub profile.
UPDATE model_route
SET profile_ref = 'profile-stub-default'
WHERE COALESCE(profile_ref, '') = '';
