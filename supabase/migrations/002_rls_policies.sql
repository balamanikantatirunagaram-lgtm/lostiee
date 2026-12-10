-- ==============================================================================
-- 002_rls_policies.sql
-- Supabase Row Level Security Policies
-- ==============================================================================

ALTER TABLE profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE lost_reports ENABLE ROW LEVEL SECURITY;
ALTER TABLE found_reports ENABLE ROW LEVEL SECURITY;
ALTER TABLE verification_questions ENABLE ROW LEVEL SECURITY;
ALTER TABLE verification_responses ENABLE ROW LEVEL SECURITY;
ALTER TABLE notifications ENABLE ROW LEVEL SECURITY;
ALTER TABLE recovery_records ENABLE ROW LEVEL SECURITY;
ALTER TABLE audit_logs ENABLE ROW LEVEL SECURITY;

-- Helper function to check admin role
CREATE OR REPLACE FUNCTION is_campus_admin()
RETURNS BOOLEAN AS $$
  SELECT EXISTS (
    SELECT 1 FROM users
    WHERE id = auth.uid()
      AND role IN ('campus_admin', 'super_admin')
      AND is_active = TRUE
  );
$$ LANGUAGE sql SECURITY DEFINER;

-- Profiles: users can view/update own profile; admins can view all
CREATE POLICY profiles_select_own ON profiles
  FOR SELECT USING (user_id = auth.uid() OR is_campus_admin());
CREATE POLICY profiles_update_own ON profiles
  FOR UPDATE USING (user_id = auth.uid() OR is_campus_admin());

-- Lost reports: authenticated students can read public fields; owners & admins can mutate
CREATE POLICY lost_reports_select ON lost_reports
  FOR SELECT USING (auth.role() = 'authenticated');
CREATE POLICY lost_reports_insert ON lost_reports
  FOR INSERT WITH CHECK (user_id = auth.uid());
CREATE POLICY lost_reports_update ON lost_reports
  FOR UPDATE USING (user_id = auth.uid() OR is_campus_admin());

-- Found reports: authenticated students can read; owners & admins can mutate
CREATE POLICY found_reports_select ON found_reports
  FOR SELECT USING (auth.role() = 'authenticated');
CREATE POLICY found_reports_insert ON found_reports
  FOR INSERT WITH CHECK (user_id = auth.uid());
CREATE POLICY found_reports_update ON found_reports
  FOR UPDATE USING (user_id = auth.uid() OR is_campus_admin());

-- Verification questions: NEVER expose expected_answer to students via direct table select.
-- Only admins or backend service role can read verification_questions directly.
CREATE POLICY verification_questions_admin_only ON verification_questions
  FOR ALL USING (is_campus_admin());

-- Verification responses: claimants see their own responses; admins see all
CREATE POLICY verification_responses_select ON verification_responses
  FOR SELECT USING (claimant_user_id = auth.uid() OR is_campus_admin());
CREATE POLICY verification_responses_insert ON verification_responses
  FOR INSERT WITH CHECK (claimant_user_id = auth.uid());

-- Notifications: users see only their own notifications
CREATE POLICY notifications_own ON notifications
  FOR ALL USING (user_id = auth.uid() OR is_campus_admin());

-- Recovery records: involved parties or admins
CREATE POLICY recovery_records_select ON recovery_records
  FOR SELECT USING (
    is_campus_admin()
    OR EXISTS (SELECT 1 FROM lost_reports lr WHERE lr.id = lost_report_id AND lr.user_id = auth.uid())
    OR EXISTS (SELECT 1 FROM found_reports fr WHERE fr.id = found_report_id AND fr.user_id = auth.uid())
  );

-- Audit logs: admins only
CREATE POLICY audit_logs_admin_only ON audit_logs
  FOR SELECT USING (is_campus_admin());
