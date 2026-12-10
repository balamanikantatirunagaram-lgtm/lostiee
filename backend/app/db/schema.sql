CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY,
    email TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'student',
    email_verified INTEGER NOT NULL DEFAULT 1,
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS campuses (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    code TEXT UNIQUE NOT NULL,
    city TEXT NOT NULL,
    center_lat REAL NOT NULL,
    center_lng REAL NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS profiles (
    id TEXT PRIMARY KEY,
    user_id TEXT UNIQUE NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    campus_id TEXT REFERENCES campuses(id) ON DELETE SET NULL,
    full_name TEXT NOT NULL,
    student_id TEXT,
    phone TEXT,
    department TEXT,
    avatar_url TEXT,
    fcm_token TEXT,
    email_notifications INTEGER NOT NULL DEFAULT 1,
    push_notifications INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS campus_locations (
    id TEXT PRIMARY KEY,
    campus_id TEXT NOT NULL REFERENCES campuses(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    building_code TEXT,
    zone TEXT NOT NULL,
    latitude REAL NOT NULL,
    longitude REAL NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS lost_reports (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    campus_id TEXT REFERENCES campuses(id) ON DELETE SET NULL,
    location_id TEXT REFERENCES campus_locations(id) ON DELETE SET NULL,
    item_name TEXT NOT NULL,
    category TEXT NOT NULL,
    description TEXT NOT NULL,
    distinguishing_characteristics TEXT NOT NULL DEFAULT '',
    private_verification_notes TEXT NOT NULL DEFAULT '',
    last_known_location TEXT NOT NULL,
    latitude REAL,
    longitude REAL,
    lost_at TEXT NOT NULL,
    contact_preference TEXT NOT NULL DEFAULT 'in_app',
    status TEXT NOT NULL DEFAULT 'Reported',
    priority_score REAL NOT NULL DEFAULT 0.5,
    is_suspicious INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS found_reports (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    campus_id TEXT REFERENCES campuses(id) ON DELETE SET NULL,
    location_id TEXT REFERENCES campus_locations(id) ON DELETE SET NULL,
    item_name TEXT NOT NULL,
    detected_category TEXT NOT NULL,
    description TEXT NOT NULL,
    private_identifying_details TEXT NOT NULL DEFAULT '',
    discovery_location TEXT NOT NULL,
    latitude REAL,
    longitude REAL,
    found_at TEXT NOT NULL,
    found_condition TEXT NOT NULL DEFAULT 'Good',
    custody_location TEXT NOT NULL DEFAULT 'Campus Security & Lost Property Desk',
    status TEXT NOT NULL DEFAULT 'Reported',
    is_suspicious INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS item_images (
    id TEXT PRIMARY KEY,
    report_type TEXT NOT NULL,
    lost_report_id TEXT REFERENCES lost_reports(id) ON DELETE CASCADE,
    found_report_id TEXT REFERENCES found_reports(id) ON DELETE CASCADE,
    storage_path TEXT NOT NULL,
    public_url TEXT,
    is_primary INTEGER NOT NULL DEFAULT 1,
    detected_objects TEXT NOT NULL DEFAULT '[]',
    visual_attributes TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    uploaded_by TEXT REFERENCES users(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS image_embeddings (
    id TEXT PRIMARY KEY,
    image_id TEXT UNIQUE NOT NULL REFERENCES item_images(id) ON DELETE CASCADE,
    model_name TEXT NOT NULL,
    embedding TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS investigations (
    id TEXT PRIMARY KEY,
    lost_report_id TEXT REFERENCES lost_reports(id) ON DELETE CASCADE,
    found_report_id TEXT REFERENCES found_reports(id) ON DELETE CASCADE,
    status TEXT NOT NULL DEFAULT 'active',
    priority TEXT NOT NULL DEFAULT 'normal',
    summary TEXT NOT NULL DEFAULT '',
    current_stage TEXT NOT NULL DEFAULT 'intake',
    state_snapshot TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS potential_matches (
    id TEXT PRIMARY KEY,
    investigation_id TEXT REFERENCES investigations(id) ON DELETE SET NULL,
    lost_report_id TEXT NOT NULL REFERENCES lost_reports(id) ON DELETE CASCADE,
    found_report_id TEXT NOT NULL REFERENCES found_reports(id) ON DELETE CASCADE,
    overall_score REAL NOT NULL,
    image_score REAL NOT NULL,
    description_score REAL NOT NULL,
    location_score REAL NOT NULL,
    time_score REAL NOT NULL,
    category_score REAL NOT NULL,
    confidence_tier TEXT NOT NULL,
    explanation TEXT NOT NULL,
    matching_characteristics TEXT NOT NULL DEFAULT '[]',
    status TEXT NOT NULL DEFAULT 'pending',
    flagged_for_admin INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE(lost_report_id, found_report_id)
);

CREATE TABLE IF NOT EXISTS verification_questions (
    id TEXT PRIMARY KEY,
    match_id TEXT NOT NULL REFERENCES potential_matches(id) ON DELETE CASCADE,
    question_text TEXT NOT NULL,
    expected_answer TEXT NOT NULL,
    question_order INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS verification_responses (
    id TEXT PRIMARY KEY,
    match_id TEXT NOT NULL REFERENCES potential_matches(id) ON DELETE CASCADE,
    claimant_user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    answers TEXT NOT NULL DEFAULT '[]',
    evaluation_score REAL NOT NULL DEFAULT 0,
    passed INTEGER NOT NULL DEFAULT 0,
    suspicious_flag INTEGER NOT NULL DEFAULT 0,
    evaluator_notes TEXT NOT NULL DEFAULT '',
    admin_reviewed_by TEXT REFERENCES users(id) ON DELETE SET NULL,
    admin_decision TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS agent_logs (
    id TEXT PRIMARY KEY,
    investigation_id TEXT REFERENCES investigations(id) ON DELETE CASCADE,
    agent_name TEXT NOT NULL,
    action TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'completed',
    structured_output TEXT NOT NULL DEFAULT '{}',
    duration_ms INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS notifications (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    match_id TEXT REFERENCES potential_matches(id) ON DELETE SET NULL,
    title TEXT NOT NULL,
    body TEXT NOT NULL,
    notification_type TEXT NOT NULL DEFAULT 'match_alert',
    channel TEXT NOT NULL DEFAULT 'in_app',
    dedupe_key TEXT UNIQUE,
    is_read INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS recovery_records (
    id TEXT PRIMARY KEY,
    match_id TEXT UNIQUE NOT NULL REFERENCES potential_matches(id) ON DELETE CASCADE,
    lost_report_id TEXT NOT NULL REFERENCES lost_reports(id) ON DELETE CASCADE,
    found_report_id TEXT NOT NULL REFERENCES found_reports(id) ON DELETE CASCADE,
    custody_location TEXT NOT NULL,
    scheduled_handover_at TEXT,
    approved_by_admin_id TEXT REFERENCES users(id) ON DELETE SET NULL,
    handover_code TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'Awaiting Handover',
    owner_confirmed INTEGER NOT NULL DEFAULT 0,
    finder_or_authority_confirmed INTEGER NOT NULL DEFAULT 0,
    completed_at TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS audit_logs (
    id TEXT PRIMARY KEY,
    actor_user_id TEXT REFERENCES users(id) ON DELETE SET NULL,
    action TEXT NOT NULL,
    resource_type TEXT NOT NULL,
    resource_id TEXT,
    details TEXT NOT NULL DEFAULT '{}',
    ip_address TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS system_settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_images_lost ON item_images(lost_report_id, is_primary DESC, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_images_found ON item_images(found_report_id, is_primary DESC, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_lost_campus_status ON lost_reports(campus_id, status);
CREATE INDEX IF NOT EXISTS idx_found_campus_status ON found_reports(campus_id, status);
CREATE INDEX IF NOT EXISTS idx_lost_user_created ON lost_reports(user_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_found_user_created ON found_reports(user_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_unread_notifications ON notifications(user_id) WHERE is_read = 0;
CREATE INDEX IF NOT EXISTS idx_notifications_user_created ON notifications(user_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_logs_investigation ON agent_logs(investigation_id, created_at);
CREATE INDEX IF NOT EXISTS idx_verification_match ON verification_responses(match_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_lost_match_time ON lost_reports(campus_id, lost_at, id)
    WHERE status NOT IN ('Verification Passed', 'Awaiting Handover', 'Recovered', 'Closed');
CREATE INDEX IF NOT EXISTS idx_found_match_time ON found_reports(campus_id, found_at, id)
    WHERE status NOT IN ('Verification Passed', 'Awaiting Handover', 'Recovered', 'Closed');
CREATE INDEX IF NOT EXISTS idx_lost_browse_order ON lost_reports(created_at DESC, id DESC);
CREATE INDEX IF NOT EXISTS idx_found_browse_order ON found_reports(created_at DESC, id DESC);
