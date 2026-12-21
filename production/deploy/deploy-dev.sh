#!/usr/bin/env bash
set -euo pipefail
PROJECT=angkasa-518407
REGION=asia-southeast1
INSTANCE="$PROJECT:$REGION:angkasa-db-dev"
PREFIX=angkasa-dev
API=angkasa-membership-dev
OCR=angkasa-ocr-dev
MIGRATE=angkasa-migrate-dev
REGISTRY="$REGION-docker.pkg.dev/$PROJECT/angkasa"
G=(gcloud --project="$PROJECT" --quiet)
FIREBASE_SECRET="$PREFIX-firebase-web-api-key"
FIREBASE_VERSION=$("${G[@]}" secrets versions describe latest --secret="$FIREBASE_SECRET" --format='value(name)') ||
  { echo "Run bash production/deploy/configure-firebase-dev.sh first."; exit 1; }
FIREBASE_VERSION="${FIREBASE_VERSION##*/}"
[[ "$FIREBASE_VERSION" =~ ^[0-9]+$ ]] || { echo "Invalid Firebase key secret version."; exit 1; }

[[ "$(git branch --show-current)" == feature/production-membership-core ]] || { echo "Check out the production development branch."; exit 1; }
[[ -z "$(git status --porcelain)" ]] || { echo "Use a clean checkout."; exit 1; }
TAG=$(git rev-parse --short=12 HEAD)
# Upload only the clean committed checkout, with build identity isolated from runtime secrets.
"${G[@]}" builds submit --region=global --config=production/cloudbuild.dev.yaml --substitutions="_TAG=$TAG,_REGION=$REGION" --service-account="projects/$PROJECT/serviceAccounts/angkasa-build@$PROJECT.iam.gserviceaccount.com" --gcs-source-staging-dir="gs://$PROJECT-dev-build-source/source" .
# Execute migration with admin secrets scoped to this job; no admin password enters API container.
"${G[@]}" run jobs deploy "$MIGRATE" --region="$REGION" --image="$REGISTRY/$MIGRATE:$TAG" --service-account="angkasa-dev-migrate@$PROJECT.iam.gserviceaccount.com" --set-cloudsql-instances="$INSTANCE" --set-env-vars="PGHOST=/cloudsql/$INSTANCE,PGDATABASE=angkasa_dev" --set-secrets="PGPASSWORD=$PREFIX-db-admin-pw:latest,APP_PASSWORD=$PREFIX-db-app-pw:latest" --tasks=1 --max-retries=0 --task-timeout=300s
"${G[@]}" run jobs execute "$MIGRATE" --region="$REGION" --wait
"${G[@]}" run deploy "$OCR" --region="$REGION" --image="$REGISTRY/$OCR:$TAG" --service-account="angkasa-dev-ocr@$PROJECT.iam.gserviceaccount.com" --no-allow-unauthenticated --port=8080 --cpu=2 --memory=1Gi --concurrency=1 --min-instances=0 --max-instances=1 --timeout=310s
"${G[@]}" run services add-iam-policy-binding "$OCR" --region="$REGION" --member="serviceAccount:angkasa-dev-api@$PROJECT.iam.gserviceaccount.com" --role=roles/run.invoker >/dev/null
OCR_URL=$("${G[@]}" run services describe "$OCR" --region="$REGION" --format='value(status.url)')
"${G[@]}" run deploy "$API" --region="$REGION" --image="$REGISTRY/$API:$TAG" --service-account="angkasa-dev-api@$PROJECT.iam.gserviceaccount.com" --no-allow-unauthenticated --port=8080 --cpu=1 --memory=512Mi --concurrency=4 --min-instances=0 --max-instances=2 --timeout=360s --execution-environment=gen2 --add-cloudsql-instances="$INSTANCE" --set-secrets="ConnectionStrings__Membership=$PREFIX-db-connection:latest,Firebase__WebApiKey=$FIREBASE_SECRET:$FIREBASE_VERSION" --set-env-vars="Firebase__ProjectId=$PROJECT,Ocr__Enabled=true,Ocr__WorkerUrl=$OCR_URL"
API_URL=$("${G[@]}" run services describe "$API" --region="$REGION" --format='value(status.url)')
if [[ "${ANGKASA_DEV_BROWSER_APPROVED:-no}" == yes ]]; then
  bash production/deploy/enable-browser-demo.sh
else
  echo "Private DEV service: $API_URL"
# Use current account for authenticated proxy; no public access grant.
echo "Grant only the approved tester roles/run.invoker on $API if needed."
echo "Run: gcloud run services proxy $API --project=$PROJECT --region=$REGION --port=8080"
fi
