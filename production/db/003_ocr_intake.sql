BEGIN;
CREATE TABLE IF NOT EXISTS angkasa.ocr_intake (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    created_by text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    proposed_data jsonb NOT NULL CHECK(jsonb_typeof(proposed_data)='object'),
    application_id uuid UNIQUE REFERENCES angkasa.application(id),
    reviewed_by text,
    reviewed_at timestamptz,
    CHECK ((application_id IS NULL AND reviewed_by IS NULL AND reviewed_at IS NULL) OR
           (application_id IS NOT NULL AND reviewed_by IS NOT NULL AND reviewed_at IS NOT NULL))
);
CREATE INDEX IF NOT EXISTS ix_ocr_intake_owner ON angkasa.ocr_intake(created_by,created_at DESC);
COMMIT;
