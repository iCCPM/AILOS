-- TP-30: crawl_fetch_log.trigger_source (manual | auto)

ALTER TABLE crawl_fetch_log
    ADD COLUMN IF NOT EXISTS trigger_source text NOT NULL DEFAULT 'auto';

ALTER TABLE crawl_fetch_log
    DROP CONSTRAINT IF EXISTS crawl_fetch_log_trigger_source_check;

ALTER TABLE crawl_fetch_log
    ADD CONSTRAINT crawl_fetch_log_trigger_source_check
    CHECK (trigger_source IN ('manual', 'auto'));
