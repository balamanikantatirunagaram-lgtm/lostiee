-- Run from the provisioning role with search_path set to lostiee.
-- The hosted database uses pgvector installed in the public schema.
ALTER TABLE image_embeddings
    ADD COLUMN IF NOT EXISTS visual_vector public.vector(512)
    GENERATED ALWAYS AS (embedding::public.vector(512)) STORED;

CREATE INDEX IF NOT EXISTS idx_visual_vector_hnsw
    ON image_embeddings USING hnsw (visual_vector public.vector_cosine_ops);

CREATE TABLE IF NOT EXISTS image_media (
    image_id TEXT PRIMARY KEY REFERENCES item_images(id) ON DELETE CASCADE,
    body BYTEA NOT NULL
);

REVOKE ALL ON SCHEMA lostiee FROM PUBLIC, anon, authenticated;
GRANT USAGE ON SCHEMA lostiee, public TO lostiee_runtime;
REVOKE ALL ON ALL TABLES IN SCHEMA lostiee FROM PUBLIC, anon, authenticated;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA lostiee TO lostiee_runtime;

DO $$
DECLARE
    table_name TEXT;
BEGIN
    FOR table_name IN SELECT tablename FROM pg_catalog.pg_tables WHERE schemaname = 'lostiee'
    LOOP
        EXECUTE format('ALTER TABLE lostiee.%I ENABLE ROW LEVEL SECURITY', table_name);
        EXECUTE format('DROP POLICY IF EXISTS runtime_access ON lostiee.%I', table_name);
        EXECUTE format(
            'CREATE POLICY runtime_access ON lostiee.%I TO lostiee_runtime USING (true) WITH CHECK (true)',
            table_name
        );
    END LOOP;
END $$;
