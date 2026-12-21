# ANGKASA controlled DEV environment

Project `angkasa-518407`, Singapore `asia-southeast1`. The original `angkasa-web` demo and its deployment triggers are untouched. No real applicant data until release gates are completed.

## Step 1 — provision
Clone the feature branch in a clean Cloud Shell directory:
```bash
git clone --branch feature/production-membership-core https://github.com/saravananmichel/source_angkasa.git angkasa-dev
cd angkasa-dev
ANGKASA_DEV_APPROVED=yes bash production/deploy/provision-dev.sh
```
Dedicated PostgreSQL 16 Enterprise shared-core db-f1-micro, 10 GB, zonal, backups and deletion protection. Cloud SQL runs and incurs cost even while Cloud Run scales to zero. Cloud SQL Auth Proxy sockets carry database traffic; no authorized networks are configured by this script. The three runtime accounts have narrow responsibilities. The OCR worker has no DB, storage or secrets grant. The migration account has an admin password; the API only receives its own limited connection secret.

If a resource already exists, the script will not silently replace its credentials. Check role permissions, DB edition, network settings and secrets in the console. Never paste secret contents into chat.

## Step 2 — Firebase (manual console steps)
1. Open https://console.firebase.google.com/ and add Firebase to the existing GCP project **angkasa-518407** (do not create another GCP project).
2. Authentication → Get started → Sign-in method → enable Email/Password.
3. Project settings → Your apps → Add Web app, name ANGKASA DEV. Firebase Hosting is not needed. Copy only the web API key, not any service account credentials.
4. In Cloud Shell, store it once in Secret Manager. The deployment pins the enabled secret version in the Cloud Run revision.
```bash
bash production/deploy/configure-firebase-dev.sh
```
5. Create distinct test identities and assign roles. Do not grant application admin to public users:
```bash
python3 -m venv ~/angkasa-admin-venv
source ~/angkasa-admin-venv/bin/activate
pip install firebase-admin
gcloud auth application-default login
python production/deploy/onboard-dev.py --email YOUR_OFFICER_EMAIL --role officer
python production/deploy/onboard-dev.py --email YOUR_APPROVER_EMAIL --role approver
deactivate
```
Use actual addresses that you control. The helper prompts before account creation/role changes and does not reset existing passwords. Sign in again after changes.

## Step 3 — build and deploy
```bash
bash production/deploy/deploy-dev.sh
```
Builds three commit-tagged images, runs the private DB migration job, deploys the private OCR worker and then deploys the private Membership service. Only the API service identity receives OCR invoker access. The runtime API never receives the migration credential. No existing demo trigger changes.

## Step 4 — smoke and use
```bash
PROJECT=angkasa-518407
REGION=asia-southeast1
SERVICE=angkasa-membership-dev
URL=$(gcloud run services describe "$SERVICE" --project="$PROJECT" --region="$REGION" --format='value(status.url)')
curl -fsS -H "Authorization: Bearer $(gcloud auth print-identity-token)" "$URL/health"; echo
curl -fsS -H "Authorization: Bearer $(gcloud auth print-identity-token)" "$URL/ready"; echo
# Expected 401 (IAM succeeds, application authentication fails)
curl -s -o /dev/null -w '%{http_code}\n' -H "Authorization: Bearer $(gcloud auth print-identity-token)" "$URL/api/me"
```
If your active Google account does not have invoker access, grant that specific user `roles/run.invoker` on the membership service only (not allUsers, not allAuthenticatedUsers):
```bash
gcloud run services add-iam-policy-binding angkasa-membership-dev --project=angkasa-518407 --region=asia-southeast1 --member="user:YOUR_GOOGLE_ACCOUNT" --role=roles/run.invoker
```
Start the authenticated proxy:
```bash
gcloud run services proxy angkasa-membership-dev --project=angkasa-518407 --region=asia-southeast1 --port=8080
```
Cloud Shell **Web Preview → Preview on port 8080**, then sign in with the Firebase test officer. The application uses its own `X-Angkasa-Session` header, leaving Cloud Run IAM's Authorization header separate. Create a synthetic draft, sign out and back in, verify persistence, upload the synthetic sample in OCR, review and save. Test wrong role and duplicate SKM rejection. Supporting-document submission is intentionally blocked until trusted upload, scanning and verification are ready; do not fabricate evidence.

## Optional: shareable browser DEV demo
For synthetic data only, a project administrator can opt in to regular-browser access (no Cloud Shell proxy):
```bash
ANGKASA_DEV_BROWSER_APPROVED=yes bash production/deploy/enable-browser-demo.sh
```
The script checks application token denial while behind Cloud Run IAM, opens only the membership HTTP entry point, verifies anonymous read/write denial at key API routes, checks the OCR worker remains private, and attempts to remove the public IAM binding if verification fails. The static login, public Firebase client configuration and health/readiness endpoints become reachable; applicant data and write operations require a valid Firebase session and role. Public requests may incur Cloud Run charges. Use synthetic data only and remove access when finished:
```bash
gcloud run services remove-iam-policy-binding angkasa-membership-dev --project=angkasa-518407 --region=asia-southeast1 --member=allUsers --role=roles/run.invoker
```
Deployments remain private by default; rerun the explicit opt-in after a new deployment if needed. To rebuild and re-enable browser access with the same verification in one command:
```bash
ANGKASA_DEV_BROWSER_APPROVED=yes bash production/deploy/deploy-dev.sh
```

## Language support
The authenticated membership interface offers English, Bahasa Melayu, Tamil and Simplified Chinese on the sign-in page and in the app header. The browser remembers only the language preference. Form values and canonical lookup identifiers remain unchanged; the 137 activity and target group choices retain their original Malay labels alongside translations in other languages. User-entered values and raw OCR output are not translated. Backend error/diagnostic messages may retain English. Review translations with native speakers before production use.

## Release checklist
- Verify worker denies anonymous invocations; if using shareable DEV browser mode verify all protected application endpoints deny unauthenticated and wrong-role callers. For production review ingress, rate limits, MFA, and threat controls.
- Review database privileges, IAM, audit, cost budget/alerts, restore, retention and runtime logs. Configure malware scanning and trusted secure document storage before any real applicant data.
- OCR worker isolates DB credentials, but fixed-coordinate OCR must be validated for real scan quality and the worker still needs hardening.
- Cloud Run service and worker scale to zero; SQL is billed independently. Stop the DEV instance when no testing is needed (service will not work until restarted); check billing and Storage lifecycle settings.

## Synthetic membership dashboard fixtures
With the existing Firebase admin virtual environment activated, run `python production/deploy/seed-demo.py --count 150` to preview and add `--execute` to create the fixtures. Requires the existing `demo@demo.com` Firebase officer and permission to deploy a temporary Cloud Run job using the existing DEV migration identity and image. No API or OCR redeployment. The job writes to `angkasa_dev` only and is deleted after success. If the job fails, inspect its logs in Cloud Run Jobs before retrying.
The fixture generator follows the form field mapping, but does not copy personal information or create PDFs. The demo user's own records include varied synthetic workflow and channel states, labeled `[DEMO]` and `ANGKASA_SYNTHETIC_DEMO_V1`. The OCR channel is simulated, with explicitly labeled fixture intake records; no actual document extraction, payment, or evidence is created. Approved and pending states are imported test fixtures, not genuine approvals. Existing records are untouched and reruns skip matching fixture identifiers. Never use this script against production.

## Management dashboard
The management overview uses the same authorized application list from the API (up to 500 records), with six charts and filters for record date, state/zone, workflow, source, cooperative category and sector. Chart segments can select the matching filter; use Reset filters to restore the overview. The trend chart covers the latest six calendar months (shorter for recent-date filters). Member totals, declared shares and declared assets aggregate the selected applications and are not audited balances. The dashboard does not request broader data access or change the database. Synthetic fixture records remain visibly marked.
