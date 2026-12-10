-- ==============================================================================
-- 003_seed_data.sql
-- Default Campus & Locations Seed
-- ==============================================================================

INSERT INTO campuses (id, name, code, city, center_lat, center_lng)
VALUES (
  '11111111-1111-1111-1111-111111111111',
  'Northbridge University Main Campus',
  'NBU-MAIN',
  'Cambridge',
  42.3736,
  -71.1190
)
ON CONFLICT (code) DO NOTHING;

INSERT INTO campus_locations (campus_id, name, building_code, zone, latitude, longitude)
VALUES
  ('11111111-1111-1111-1111-111111111111', 'Science & Engineering Library', 'LIB-01', 'Academic Core', 42.3748, -71.1165),
  ('11111111-1111-1111-1111-111111111111', 'Student Union Commons', 'STU-02', 'Central Quad', 42.3729, -71.1198),
  ('11111111-1111-1111-1111-111111111111', 'Turing Computer Science Hall', 'CS-04', 'North Engineering', 42.3761, -71.1172),
  ('11111111-1111-1111-1111-111111111111', 'Campus Recreation Center', 'REC-01', 'West Athletics', 42.3714, -71.1235),
  ('11111111-1111-1111-1111-111111111111', 'Campus Security & Lost Property Desk', 'SEC-00', 'Main Gate', 42.3732, -71.1211)
ON CONFLICT DO NOTHING;
