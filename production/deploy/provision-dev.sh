#!/usr/bin/env bash
# Run manually in the authorised ANGKASA Cloud Shell. Dedicated DEV resources only.
set -euo pipefail
PROJECT=angkasa-518407
REGION=asia-southeast1
INSTANCE=angkasa-db-dev
PREFIX=angkasa-dev
BUILD=angkasa-build
API=angkasa-dev-api
OCR=angkasa-dev-ocr
MIGRATE=angkasa-dev-migrate
G=(gcloud --project="$PROJECT" --quiet)
: "${ANGKASA_DEV_APPROVED:?Set ANGKASA_DEV_APPROVED=yes to acknowledge billed resources}"
[[ "$ANGKASA_DEV_APPROVED" == yes ]] || exit 1
echo "Preparing dedicated ANGKASA DEV resources in $PROJECT / $REGION"
"${G[@]}" services enable sqladmin.googleapis.com secretmanager.googleapis.com run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com identitytoolkit.googleapis.com firebase.googleapis.com storage.googleapis.com
for sa in "$API" "$OCR" "$MIGRATE"; do
  "${G[@]}" iam service-accounts describe "$sa@$PROJECT.iam.gserviceaccount.com" >/dev/null 2>&1 ||
  "${G[@]}" iam service-accounts create "$sa" --display-name="$sa"
done
for sa in "$API" "$MIGRATE"; do
  "${G[@]}" projects add-iam-policy-binding "$PROJECT" --member="serviceAccount:$sa@$PROJECT.iam.gserviceaccount.com" --role=roles/cloudsql.client --condition=None >/dev/null
done
# The API verifies Firebase user revocation; only read access is granted.
"${G[@]}" projects add-iam-policy-binding "$PROJECT" --member="serviceAccount:$API@$PROJECT.iam.gserviceaccount.com" --role=roles/firebaseauth.viewer --condition=None >/dev/null
"${G[@]}" artifacts repositories describe angkasa --location="$REGION" >/dev/null
# Create dedicated source staging bucket; grant only the build account read access to source.
STAGING="gs://$PROJECT-dev-build-source"
if ! "${G[@]}" storage buckets describe "$STAGING" >/dev/null 2>&1; then
  "${G[@]}" storage buckets create "$STAGING" --location="$REGION" --uniform-bucket-level-access --public-access-prevention
fi
"${G[@]}" storage buckets add-iam-policy-binding "$STAGING" --member="serviceAccount:$BUILD@$PROJECT.iam.gserviceaccount.com" --role=roles/storage.objectViewer >/dev/null
"${G[@]}" artifacts repositories add-iam-policy-binding angkasa --location="$REGION" --member="serviceAccount:$BUILD@$PROJECT.iam.gserviceaccount.com" --role=roles/artifactregistry.writer >/dev/null
"${G[@]}" projects add-iam-policy-binding "$PROJECT" --member="serviceAccount:$BUILD@$PROJECT.iam.gserviceaccount.com" --role=roles/logging.logWriter --condition=None >/dev/null
secret_exists(){ "${G[@]}" secrets describe "$1" >/dev/null 2>&1; }
secret_new(){ printf %s "$2" | "${G[@]}" secrets create "$1" --replication-policy=automatic --data-file=- >/dev/null; }
# Never replace a pre-existing database password silently.
if "${G[@]}" sql instances describe "$INSTANCE" >/dev/null 2>&1; then
  actual=$("${G[@]}" sql instances describe "$INSTANCE" --format='value(region)')
  [[ "$actual" == "$REGION" ]] || { echo "Instance exists in unexpected region; stop."; exit 1; }
  secret_exists "$PREFIX-db-admin-pw" || { echo "Existing instance without managed admin secret. Stop and reconcile."; exit 1; }
else
  if ! secret_exists "$PREFIX-db-admin-pw"; then secret_new "$PREFIX-db-admin-pw" "$(openssl rand -hex 32)"; fi
  ADMIN_PW=$("${G[@]}" secrets versions access latest --secret="$PREFIX-db-admin-pw")
  "${G[@]}" sql instances create "$INSTANCE" --region="$REGION" --database-version=POSTGRES_16 --edition=enterprise --tier=db-f1-micro --storage-size=10GB --assign-ip --availability-type=zonal --backup-start-time=18:00 --deletion-protection --root-password="$ADMIN_PW"
  unset ADMIN_PW
fi
"${G[@]}" sql databases describe angkasa_dev --instance="$INSTANCE" >/dev/null 2>&1 ||
"${G[@]}" sql databases create angkasa_dev --instance="$INSTANCE"
if ! secret_exists "$PREFIX-db-app-pw"; then secret_new "$PREFIX-db-app-pw" "$(openssl rand -hex 32)"; fi
if ! secret_exists "$PREFIX-db-connection"; then
  APP_PW=$("${G[@]}" secrets versions access latest --secret="$PREFIX-db-app-pw")
  secret_new "$PREFIX-db-connection" "Host=/cloudsql/$PROJECT:$REGION:$INSTANCE;Database=angkasa_dev;Username=angkasa_app;Password=$APP_PW;Maximum Pool Size=5;Timeout=15;Command Timeout=30"
  unset APP_PW
fi
for secret in "$PREFIX-db-admin-pw" "$PREFIX-db-app-pw"; do
  "${G[@]}" secrets add-iam-policy-binding "$secret" --member="serviceAccount:$MIGRATE@$PROJECT.iam.gserviceaccount.com" --role=roles/secretmanager.secretAccessor >/dev/null
done
"${G[@]}" secrets add-iam-policy-binding "$PREFIX-db-connection" --member="serviceAccount:$API@$PROJECT.iam.gserviceaccount.com" --role=roles/secretmanager.secretAccessor >/dev/null
echo "DEV provisioning complete. No changes to angkasa-web. Next: configure Firebase Auth and deploy."
