-- ==============================================================================
-- 001_initial_schema.sql
-- The Lost & Found Detective — Normalized PostgreSQL + pgvector Schema
-- ==============================================================================

CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pgcrypto";
CREATE EXTENSION IF NOT EXISTS "vector";

-- Enums
DO $$ BEGIN
  CREATE TYPE user_role AS ENUM ('student', 'campus_admin', 'super_admin');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
  CREATE TYPE item_category AS ENUM (
    'Electronics', 'ID Cards', 'Wallets', 'Books',
    'Clothing', 'Bags', 'Accessories', 'Keys', 'Other'
  );
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
  CREATE TYPE report_status AS ENUM (
    'Reported',
    'Under Investigation',
    'Potential Match Found',
    'Awaiting Verification',
    'Verification Passed',
    'Awaiting Handover',
    'Recovered',
    'Closed',
    'Disputed'
  );
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

-- 1. users (mirrors/extends auth.users for standalone or Supabase compatibility)
CREATE TABLE IF NOT EXISTS users (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  email TEXT UNIQUE NOT NULL,
  password_hash TEXT,
  role user_role NOT NULL DEFAULT 'student',
  email_verified BOOLEAN NOT NULL DEFAULT FALSE,
  is_active BOOLEAN NOT NULL DEFAULT TRUE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 2. campuses
CREATE TABLE IF NOT EXISTS campuses (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  name TEXT NOT NULL,
  code TEXT UNIQUE NOT NULL,
  city TEXT NOT NULL,
  center_lat DOUBLE PRECISION NOT NULL,
  center_lng DOUBLE PRECISION NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 3. profiles
CREATE TABLE IF NOT EXISTS profiles (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  user_id UUID UNIQUE NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  campus_id UUID REFERENCES campuses(id) ON DELETE SET NULL,
  full_name TEXT NOT NULL,
  student_id TEXT,
  phone TEXT,
  department TEXT,
  avatar_url TEXT,
  fcm_token TEXT,
  email_notifications BOOLEAN NOT NULL DEFAULT TRUE,
  push_notifications BOOLEAN NOT NULL DEFAULT TRUE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 4. campus_locations
CREATE TABLE IF NOT EXISTS campus_locations (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  campus_id UUID NOT NULL REFERENCES campuses(id) ON DELETE CASCADE,
  name TEXT NOT NULL,
  building_code TEXT,
  zone TEXT NOT NULL,
  latitude DOUBLE PRECISION NOT NULL,
  longitude DOUBLE PRECISION NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 5. lost_reports
CREATE TABLE IF NOT EXISTS lost_reports (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  campus_id UUID REFERENCES campuses(id) ON DELETE SET NULL,
  location_id UUID REFERENCES campus_locations(id) ON DELETE SET NULL,
  item_name TEXT NOT NULL,
  category item_category NOT NULL DEFAULT 'Other',
  description TEXT NOT NULL,
  distinguishing_characteristics TEXT NOT NULL DEFAULT '',
  private_verification_notes TEXT NOT NULL DEFAULT '',
  last_known_location TEXT NOT NULL,
  latitude DOUBLE PRECISION,
  longitude DOUBLE PRECISION,
  lost_at TIMESTAMPTZ NOT NULL,
  contact_preference TEXT NOT NULL DEFAULT 'in_app',
  status report_status NOT NULL DEFAULT 'Reported',
  priority_score DOUBLE PRECISION NOT NULL DEFAULT 0.5,
  is_suspicious BOOLEAN NOT NULL DEFAULT FALSE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 6. found_reports
CREATE TABLE IF NOT EXISTS found_reports (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  campus_id UUID REFERENCES campuses(id) ON DELETE SET NULL,
  location_id UUID REFERENCES campus_locations(id) ON DELETE SET NULL,
  item_name TEXT NOT NULL,
  detected_category item_category NOT NULL DEFAULT 'Other',
  description TEXT NOT NULL,
  private_identifying_details TEXT NOT NULL DEFAULT '',
  discovery_location TEXT NOT NULL,
  latitude DOUBLE PRECISION,
  longitude DOUBLE PRECISION,
  found_at TIMESTAMPTZ NOT NULL,
  found_condition TEXT NOT NULL DEFAULT 'Good',
  custody_location TEXT NOT NULL DEFAULT 'Campus Security Desk',
  status report_status NOT NULL DEFAULT 'Reported',
  is_suspicious BOOLEAN NOT NULL DEFAULT FALSE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 7. item_images
CREATE TABLE IF NOT EXISTS item_images (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  report_type TEXT NOT NULL CHECK (report_type IN ('lost', 'found')),
  lost_report_id UUID REFERENCES lost_reports(id) ON DELETE CASCADE,
  found_report_id UUID REFERENCES found_reports(id) ON DELETE CASCADE,
  storage_path TEXT NOT NULL,
  public_url TEXT,
  is_primary BOOLEAN NOT NULL DEFAULT TRUE,
  detected_objects JSONB NOT NULL DEFAULT '[]'::jsonb,
  visual_attributes JSONB NOT NULL DEFAULT '{}'::jsonb,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 8. image_embeddings (512-dim CLIP/SigLIP compatible pgvector)
CREATE TABLE IF NOT EXISTS image_embeddings (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  image_id UUID UNIQUE NOT NULL REFERENCES item_images(id) ON DELETE CASCADE,
  model_name TEXT NOT NULL,
  embedding vector(512) NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 9. investigations
CREATE TABLE IF NOT EXISTS investigations (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  lost_report_id UUID REFERENCES lost_reports(id) ON DELETE CASCADE,
  found_report_id UUID REFERENCES found_reports(id) ON DELETE CASCADE,
  status TEXT NOT NULL DEFAULT 'active',
  priority TEXT NOT NULL DEFAULT 'normal',
  summary TEXT NOT NULL DEFAULT '',
  current_stage TEXT NOT NULL DEFAULT 'intake',
  state_snapshot JSONB NOT NULL DEFAULT '{}'::jsonb,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 10. potential_matches
CREATE TABLE IF NOT EXISTS potential_matches (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  investigation_id UUID REFERENCES investigations(id) ON DELETE SET NULL,
  lost_report_id UUID NOT NULL REFERENCES lost_reports(id) ON DELETE CASCADE,
  found_report_id UUID NOT NULL REFERENCES found_reports(id) ON DELETE CASCADE,
  overall_score DOUBLE PRECISION NOT NULL,
  image_score DOUBLE PRECISION NOT NULL,
  description_score DOUBLE PRECISION NOT NULL,
  location_score DOUBLE PRECISION NOT NULL,
  time_score DOUBLE PRECISION NOT NULL,
  category_score DOUBLE PRECISION NOT NULL,
  confidence_tier TEXT NOT NULL,
  explanation TEXT NOT NULL,
  matching_characteristics JSONB NOT NULL DEFAULT '[]'::jsonb,
  status TEXT NOT NULL DEFAULT 'pending',
  flagged_for_admin BOOLEAN NOT NULL DEFAULT FALSE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE (lost_report_id, found_report_id)
);

-- 11. verification_questions (private expected_answer never exposed to claimant UI)
CREATE TABLE IF NOT EXISTS verification_questions (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  match_id UUID NOT NULL REFERENCES potential_matches(id) ON DELETE CASCADE,
  question_text TEXT NOT NULL,
  expected_answer TEXT NOT NULL,
  question_order INTEGER NOT NULL DEFAULT 1,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 12. verification_responses
CREATE TABLE IF NOT EXISTS verification_responses (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  match_id UUID NOT NULL REFERENCES potential_matches(id) ON DELETE CASCADE,
  claimant_user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  answers JSONB NOT NULL DEFAULT '[]'::jsonb,
  evaluation_score DOUBLE PRECISION NOT NULL DEFAULT 0,
  passed BOOLEAN NOT NULL DEFAULT FALSE,
  suspicious_flag BOOLEAN NOT NULL DEFAULT FALSE,
  evaluator_notes TEXT NOT NULL DEFAULT '',
  admin_reviewed_by UUID REFERENCES users(id) ON DELETE SET NULL,
  admin_decision TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 13. agent_logs
CREATE TABLE IF NOT EXISTS agent_logs (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  investigation_id UUID REFERENCES investigations(id) ON DELETE CASCADE,
  agent_name TEXT NOT NULL,
  action TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'completed',
  structured_output JSONB NOT NULL DEFAULT '{}'::jsonb,
  duration_ms INTEGER NOT NULL DEFAULT 0,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 14. notifications
CREATE TABLE IF NOT EXISTS notifications (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  match_id UUID REFERENCES potential_matches(id) ON DELETE SET NULL,
  title TEXT NOT NULL,
  body TEXT NOT NULL,
  notification_type TEXT NOT NULL DEFAULT 'match_alert',
  channel TEXT NOT NULL DEFAULT 'in_app',
  dedupe_key TEXT UNIQUE,
  is_read BOOLEAN NOT NULL DEFAULT FALSE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 15. recovery_records
CREATE TABLE IF NOT EXISTS recovery_records (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  match_id UUID UNIQUE NOT NULL REFERENCES potential_matches(id) ON DELETE CASCADE,
  lost_report_id UUID NOT NULL REFERENCES lost_reports(id) ON DELETE CASCADE,
  found_report_id UUID NOT NULL REFERENCES found_reports(id) ON DELETE CASCADE,
  custody_location TEXT NOT NULL,
  scheduled_handover_at TIMESTAMPTZ,
  approved_by_admin_id UUID REFERENCES users(id) ON DELETE SET NULL,
  handover_code TEXT NOT NULL,
  status report_status NOT NULL DEFAULT 'Awaiting Handover',
  owner_confirmed BOOLEAN NOT NULL DEFAULT FALSE,
  finder_or_authority_confirmed BOOLEAN NOT NULL DEFAULT FALSE,
  completed_at TIMESTAMPTZ,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 16. audit_logs
CREATE TABLE IF NOT EXISTS audit_logs (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  actor_user_id UUID REFERENCES users(id) ON DELETE SET NULL,
  action TEXT NOT NULL,
  resource_type TEXT NOT NULL,
  resource_id UUID,
  details JSONB NOT NULL DEFAULT '{}'::jsonb,
  ip_address TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_lost_reports_status ON lost_reports(status);
CREATE INDEX IF NOT EXISTS idx_lost_reports_category ON lost_reports(category);
CREATE INDEX IF NOT EXISTS idx_lost_reports_user ON lost_reports(user_id);
CREATE INDEX IF NOT EXISTS idx_found_reports_status ON found_reports(status);
CREATE INDEX IF NOT EXISTS idx_found_reports_category ON found_reports(detected_category);
CREATE INDEX IF NOT EXISTS idx_potential_matches_score ON potential_matches(overall_score DESC);
CREATE INDEX IF NOT EXISTS idx_notifications_user_read ON notifications(user_id, is_read);
CREATE INDEX IF NOT EXISTS idx_agent_logs_investigation ON agent_logs(investigation_id);
CREATE INDEX IF NOT EXISTS idx_audit_logs_created ON audit_logs(created_at DESC);

-- pgvector cosine similarity HNSW index
CREATE INDEX IF NOT EXISTS idx_image_embeddings_hnsw
  ON image_embeddings USING hnsw (embedding vector_cosine_ops);
