BEGIN;
CREATE SCHEMA IF NOT EXISTS angkasa;
CREATE TABLE IF NOT EXISTS angkasa.lookup_type (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    code text UNIQUE NOT NULL,
    name text NOT NULL
);
CREATE TABLE IF NOT EXISTS angkasa.lookup_value (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    lookup_type_id bigint NOT NULL REFERENCES angkasa.lookup_type(id),
    code text NOT NULL,
    label text NOT NULL,
    is_active boolean NOT NULL DEFAULT true,
    UNIQUE (lookup_type_id, code),
    UNIQUE (lookup_type_id, label)
);
CREATE TABLE IF NOT EXISTS angkasa.application (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    registration_number text NOT NULL,
    registration_key text GENERATED ALWAYS AS (upper(trim(registration_number))) STORED,
    cooperative_name text NOT NULL,
    workflow text NOT NULL DEFAULT 'Draft'
        CHECK (workflow IN ('Draft','Pending approval','Approved','Rejected')),
    payload jsonb NOT NULL CHECK (jsonb_typeof(payload)='object'),
    version integer NOT NULL DEFAULT 1 CHECK(version>0),
    created_by text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_by text NOT NULL,
    updated_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT uq_application_skm UNIQUE (registration_key),
    CHECK (length(trim(registration_number)) BETWEEN 1 AND 100),
    CHECK (length(trim(cooperative_name)) BETWEEN 1 AND 300)
);
CREATE INDEX IF NOT EXISTS ix_application_workflow ON angkasa.application(workflow, updated_at DESC);
CREATE TABLE IF NOT EXISTS angkasa.application_lookup (
    application_id uuid NOT NULL REFERENCES angkasa.application(id) ON DELETE CASCADE,
    lookup_id bigint NOT NULL REFERENCES angkasa.lookup_value(id),
    PRIMARY KEY(application_id, lookup_id)
);
CREATE TABLE IF NOT EXISTS angkasa.application_audit (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    application_id uuid NOT NULL REFERENCES angkasa.application(id),
    actor_uid text NOT NULL,
    action text NOT NULL,
    previous_workflow text,
    new_workflow text NOT NULL,
    record_version integer NOT NULL,
    occurred_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_application_audit_app ON angkasa.application_audit(application_id, occurred_at DESC);
-- Evidence records are populated only by a trusted document-upload service;
-- client-supplied attachment names never satisfy document checks.
CREATE TABLE IF NOT EXISTS angkasa.application_document (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    application_id uuid NOT NULL REFERENCES angkasa.application(id),
    document_type text NOT NULL CHECK(document_type IN ('SKM_CERTIFICATE','ENTRY_FEE_PROOF','BY_LAWS','MEETING_MINUTES')),
    object_key text UNIQUE NOT NULL,
    created_by text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    active boolean NOT NULL DEFAULT true
);
CREATE UNIQUE INDEX IF NOT EXISTS uq_active_document ON angkasa.application_document(application_id, document_type) WHERE active;
COMMIT;
