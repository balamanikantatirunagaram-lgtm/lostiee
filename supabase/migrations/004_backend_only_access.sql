BEGIN;

-- The current FastAPI API defines the authorization boundary. Reserve these tables
-- for a future trusted backend adapter until column-level grants and policies are wired.
DO $$
DECLARE
    table_name text;
BEGIN
    FOREACH table_name IN ARRAY ARRAY[
        'users', 'profiles', 'campuses', 'campus_locations', 'lost_reports',
        'found_reports', 'item_images', 'image_embeddings', 'investigations',
        'potential_matches', 'verification_questions', 'verification_responses',
        'agent_logs', 'notifications', 'recovery_records', 'audit_logs'
    ]
    LOOP
        EXECUTE format('ALTER TABLE public.%I ENABLE ROW LEVEL SECURITY', table_name);
        EXECUTE format('REVOKE ALL ON TABLE public.%I FROM PUBLIC, anon, authenticated', table_name);
    END LOOP;
END $$;

ALTER FUNCTION public.is_campus_admin() SET search_path TO pg_catalog, public;
REVOKE EXECUTE ON FUNCTION public.is_campus_admin() FROM PUBLIC, anon, authenticated;

COMMIT;
