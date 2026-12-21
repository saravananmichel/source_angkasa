#!/usr/bin/env bash
# Explicitly opt in to a public DEV HTTP entry point, with Firebase application auth.
# Synthetic data only. Neither OCR worker nor database IAM is changed.
set -Eeuo pipefail
PROJECT=angkasa-518407
REGION=asia-southeast1
SERVICE=angkasa-membership-dev
OCR=angkasa-ocr-dev
G=(gcloud --project="$PROJECT" --quiet)
: "${ANGKASA_DEV_BROWSER_APPROVED:?Set ANGKASA_DEV_BROWSER_APPROVED=yes to expose the DEV login page to the internet}"
[[ "$ANGKASA_DEV_BROWSER_APPROVED" == yes ]] || exit 1
URL=$("${G[@]}" run services describe "$SERVICE" --region="$REGION" --format='value(status.url)')
OCR_URL=$("${G[@]}" run services describe "$OCR" --region="$REGION" --format='value(status.url)')
TOKEN=$(gcloud auth print-identity-token)
status(){ curl --silent --show-error --max-time 30 -o /dev/null -w '%{http_code}' "$@"; }
deny(){
  local actual
  actual=$(status "$@") || return 1
  [[ "$actual" == 401 || "$actual" == 403 ]] || { echo "Unexpected protected endpoint HTTP $actual"; return 1; }
}
# Ensure the current service works behind IAM, while the application rejects
# an invalid Firebase token even for a valid Google Cloud caller.
[[ "$(status -H "Authorization: Bearer $TOKEN" "$URL/health")" == 200 ]]
for route in /api/me /api/lookups /api/applications; do
  deny -H "Authorization: Bearer $TOKEN" -H "X-Angkasa-Session: Bearer invalid-test-token" "$URL$route"
done
unset TOKEN
deny "$OCR_URL/health"
echo "Preflight passed. Exposing only the DEV Membership HTTP entry point."
"${G[@]}" run services add-iam-policy-binding "$SERVICE" --region="$REGION" --member=allUsers --role=roles/run.invoker >/dev/null
rollback(){
  trap - ERR
  echo "Browser-access verification failed. Restoring private Cloud Run IAM access."
  "${G[@]}" run services remove-iam-policy-binding "$SERVICE" --region="$REGION" --member=allUsers --role=roles/run.invoker >/dev/null ||
     echo "IMPORTANT: rollback failed; remove allUsers from the service IAM policy manually."
}
trap 'rollback' ERR
# IAM changes may take a short time to propagate.
opened=no
for try in {1..12}; do
  if [[ "$(status "$URL/")" == 200 ]]; then opened=yes; break; fi
  sleep 5
done
[[ "$opened" == yes ]]
[[ "$(status "$URL/api/config")" == 200 ]]
for route in /api/me /api/lookups /api/applications /api/applications/00000000-0000-0000-0000-000000000000; do
  deny "$URL$route"
  deny -H "X-Angkasa-Session: Bearer invalid-test-token" "$URL$route"
done
deny -X POST -H 'Content-Type: application/json' --data '{}' "$URL/api/applications"
deny -X PUT -H 'Content-Type: application/json' --data '{}' "$URL/api/applications/00000000-0000-0000-0000-000000000000"
deny -X POST -H 'Content-Type: application/json' --data '{"action":"approve","version":1}' "$URL/api/applications/00000000-0000-0000-0000-000000000000/decision"
deny -X POST -H 'Content-Type: application/pdf' --data '' "$URL/api/ocr/intake"
deny "$OCR_URL/health"
trap - ERR
echo "Browser entry point accessible; anonymous/invalid-session data and write checks denied."
echo "Open in a normal browser: $URL"
echo "Sign in with an approved Firebase test account. Synthetic data only."
