# ANGKASA production membership core (development branch)

The existing demo remains deployed from Angkasa_pipeline. This branch introduces a separate .NET 8 service that serves the existing UI with a production-only adapter; no real applicant information should be used until acceptance testing and security review are complete.

## Implemented foundation
- PostgreSQL application records with database-generated IDs, unique normalized SKM registration number, optimistic locking, timestamps and audit events.
- Shared lookup types/values and relational application lookup mapping. State/zone and extended ALK/designation values from the prototype need ANGKASA sign-off before launch.
- Firebase Admin ID token verification with revocation checks, explicit custom claim `angkasa_role` (officer, approver, admin) and server-side permissions. No privileged role is inferred from email or provided by callers.
- Enforced workflow and segregation of duties. Only a draft owner or admin may modify drafts; approvers/admin cannot approve their own applications. Submission and approval require verified foundation document records. The document upload service is not implemented yet, so submit deliberately fails closed.
- Production-only UI preserves the existing design, uses authenticated REST endpoints and keeps tokens and application records in memory only. Sample simulation and local file selectors are disabled.
- JSONB retains the detailed form fields; core identity, workflow, master mappings and audit are relational. Further normalization, full field validation and scoped visibility need business confirmation.
- Dedicated Dockerfiles and CI; no changes to demo Cloud Run triggers or resources. See [DEV GCP runbook](deploy/DEV-GCP.md).

## Setup for controlled development
1. Create a separate development PostgreSQL database and migration role. Apply `db/001_membership.sql`, `db/002_lookup_seed.sql`, then `db/003_ocr_intake.sql`. Give runtime access only to required tables/sequences, not ownership or DDL. Deny runtime DELETE/UPDATE of audit and writes to document evidence until the trusted upload service is implemented.
2. Register a Firebase project and enable an approved sign-in method. Assign the `angkasa_role` custom claim via a separately authorised admin process. Provide the Firebase web API key and project ID via environment variables; do not commit credentials.
3. Configure the Firebase Admin service identity with the permissions required for revocation checks. Prefer Application Default Credentials, never service-account key files.
4. Provide `Firebase__ProjectId`, `Firebase__WebApiKey`, and `ConnectionStrings__Membership` from secure runtime configuration; use TLS or the Cloud SQL connector and a limited runtime DB user. Use a separate service name, not the working demo.
5. Run locally: `dotnet run --project production/api/Angkasa.Api.csproj` (API only; the production Dockerfile packages the UI). Build the container using `docker build -f production/Dockerfile -t angkasa-prod .`. For real deployment use an appropriate authenticated ingress strategy compatible with Firebase bearer authorization, and explicit infrastructure approval.

## Release gates (not production ready)
- GCP/Firebase/Cloud SQL provisioning, secret configuration and role onboarding.
- End-to-end API authentication and role tests against a controlled Firebase tenant; test all deny cases and scope record access to the business policy.
- Secure GCS upload/download, content validation, malware scanning, retention and evidence registration; do not bypass the document gate.
- Harden the isolated OCR worker service (no DB credential access); malware scan PDFs, implement retention and recovery policies, test varied handwriting and alignment, and validate corrected-field audit detail. OCR is disabled by default until explicitly enabled in a controlled test environment.
- Confirm online tabs 3/4, all master data, payment and approval rules; database backups, monitoring, load testing, privacy review and penetration testing.
- Deploy and verify the new dedicated development service, then UAT before production.

No personal records, raw forms, account secrets, production GCP resources or live production deployment have been added. Production login requires actual Firebase configuration; no mock authentication fallback exists.

## OCR development integration
- The supplied V5 parser is now included; V6 checks page identity/order and invokes V5.
- `ocr/membership_intake.py` maps actual extracted values to the existing membership form, preserves field confidence/regions, flags uncertain lookups and never infers approval, declarations or supporting attachments.
- The authenticated endpoint `POST /api/ocr/intake` accepts only bounded three-page PDFs, processes one at a time per container and records a server-generated intake ID. Officers review and explicitly confirm a draft; linkage and review audit are transactional. Upload bytes and temporary crop files are deleted, not stored as evidence. The intake data itself is retained in PostgreSQL; establish a formal retention and deletion policy before real data.
- Set `Ocr__Enabled=true` only in a controlled development container after migrations and infrastructure configuration with a validated private worker URL. The separate private OCR service owns the temporary subprocess and has no application DB secrets. The subprocess itself is not an additional security sandbox. Use a request timeout sufficient for the configured OCR limit, restrict concurrency and allow runtime INSERT/SELECT/UPDATE on the OCR intake table.
- Run locally with installed requirements and Tesseract: `python ocr/membership_intake.py /path/to/synthetic.pdf --result /tmp/result.json`. Run mapping tests with `python -m unittest discover -s production -p test_ocr_mapping.py`. No applicant samples or extraction outputs are committed.
- V5 uses fixed coordinates and blue ink only. The sample ran with English Tesseract in the workspace; Malay language data is included in the production container but still requires separate validation.
