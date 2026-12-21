-- Explicit synthetic fixtures, never a real approval, payment, or OCR extraction.
BEGIN;
SET LOCAL statement_timeout = '120s';
DO $$ BEGIN
    IF current_database() <> 'angkasa_dev' THEN RAISE EXCEPTION 'DEV database only'; END IF;
END $$;
SELECT pg_advisory_xact_lock(518407,150);
CREATE TEMP TABLE demo_seed ON COMMIT DROP AS
SELECT gen_random_uuid() AS id, CASE WHEN x.payload->>'source'='OCR' THEN gen_random_uuid() END AS intake_id,
       x.payload, x.workflow, x.date::date AS created_date, :'demo_owner'::text AS owner_uid
FROM jsonb_to_recordset($fixture$__FIXTURE_JSON__$fixture$::jsonb) AS x(payload jsonb,workflow text,date text);
-- Never modify an existing record; fail if a fixture identifier collides with a non-fixture or different owner.
DO $$ BEGIN
    IF EXISTS (SELECT 1 FROM demo_seed s JOIN angkasa.application a ON a.registration_key=upper(s.payload->>'reg')
      WHERE a.payload->>'synthetic' IS DISTINCT FROM 'ANGKASA_SYNTHETIC_DEMO_V1' OR a.created_by<>s.owner_uid)
    THEN RAISE EXCEPTION 'Seed registration collision; no changes applied'; END IF;
END $$;
DELETE FROM demo_seed s USING angkasa.application a WHERE a.registration_key=upper(s.payload->>'reg');
CREATE TEMP TABLE demo_selection ON COMMIT DROP AS
SELECT DISTINCT s.id, v.code AS type_code, v.label
FROM demo_seed s CROSS JOIN LATERAL (
  SELECT 'sector' AS code,jsonb_array_elements_text(s.payload->'sectors') AS label
  UNION ALL SELECT 'function',jsonb_array_elements_text(s.payload->'functions')
  UNION ALL SELECT 'activity',jsonb_array_elements_text(s.payload->'activities')
  UNION ALL SELECT 'target_group',jsonb_array_elements_text(s.payload->'groups')
  UNION ALL SELECT 'category',s.payload->>'category'
  UNION ALL SELECT 'cluster',s.payload->>'cluster'
  UNION ALL SELECT 'state_zone',s.payload->>'state'
  UNION ALL SELECT 'state_zone',s.payload->>'mailstate'
  UNION ALL SELECT 'designation',b.member->>'role' FROM jsonb_array_elements(s.payload->'board') AS b(member)
) v;
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM demo_selection s WHERE NOT EXISTS (
      SELECT 1 FROM angkasa.lookup_value v JOIN angkasa.lookup_type t ON t.id=v.lookup_type_id
      WHERE t.code=s.type_code AND v.label=s.label AND v.is_active))
  THEN RAISE EXCEPTION 'Missing or inactive lookup; no changes applied'; END IF;
END $$;
INSERT INTO angkasa.application(id,registration_number,cooperative_name,workflow,payload,created_by,updated_by,created_at,updated_at)
SELECT id,payload->>'reg',payload->>'name',workflow,
    CASE WHEN intake_id IS NULL THEN payload ELSE payload||jsonb_build_object('ocrIntakeId',intake_id) END,
    owner_uid,'synthetic-dev-seed',created_date::timestamptz,created_date::timestamptz
FROM demo_seed;
INSERT INTO angkasa.application_lookup(application_id,lookup_id)
SELECT s.id,v.id FROM demo_selection s JOIN angkasa.lookup_type t ON t.code=s.type_code
JOIN angkasa.lookup_value v ON v.lookup_type_id=t.id AND v.label=s.label AND v.is_active;
-- OCR-channel examples are explicitly synthetic, not actual extracted or externally reviewed forms.
INSERT INTO angkasa.ocr_intake(id,created_by,created_at,proposed_data,application_id,reviewed_by,reviewed_at)
SELECT intake_id,owner_uid,created_date::timestamptz,
    jsonb_build_object('synthetic',true,'fields',payload,'reviewFlags',jsonb_build_array('Synthetic demo fixture; no OCR performed')),
    id,'synthetic-dev-seed',created_date::timestamptz
FROM demo_seed WHERE intake_id IS NOT NULL;
INSERT INTO angkasa.application_audit(application_id,actor_uid,action,previous_workflow,new_workflow,record_version,occurred_at)
SELECT id,'synthetic-dev-seed','synthetic_fixture_import',NULL,workflow,1,created_date::timestamptz FROM demo_seed;
-- No application_document rows are created. Simulated states are not evidence of approval.
SELECT count(*) AS newly_inserted FROM demo_seed;
SELECT workflow,count(*) FROM angkasa.application 
WHERE created_by=:'demo_owner' AND payload->>'synthetic'='ANGKASA_SYNTHETIC_DEMO_V1' GROUP BY workflow ORDER BY workflow;
COMMIT;
