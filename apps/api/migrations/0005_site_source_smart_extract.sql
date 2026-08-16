-- TP-34: site_source.smart_extract — browser-use intelligent crawl flag (default off).
ALTER TABLE site_source
    ADD COLUMN IF NOT EXISTS smart_extract boolean NOT NULL DEFAULT false;
