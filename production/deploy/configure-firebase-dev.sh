#!/usr/bin/env bash
set -euo pipefail
PROJECT=angkasa-518407
SECRET=angkasa-dev-firebase-web-api-key
G=(gcloud --project="$PROJECT" --quiet)
# Do not rotate or overwrite an existing key during routine deployment.
if ! "${G[@]}" secrets describe "$SECRET" >/dev/null 2>&1; then
  read -rsp 'Firebase Web API key: ' KEY
  echo
  [[ "$KEY" =~ ^AIza[A-Za-z0-9_-]+$ ]] || { echo "Invalid Firebase web API key format."; exit 1; }
  printf '%s' "$KEY" | "${G[@]}" secrets create "$SECRET" --replication-policy=automatic --data-file=- >/dev/null
  unset KEY
else
  echo "Firebase web API key secret already exists; keeping existing value."
fi
STATE=$("${G[@]}" secrets versions describe latest --secret="$SECRET" --format='value(state)')
[[ "$STATE" == ENABLED ]] || { echo "Latest Firebase key secret version is not enabled."; exit 1; }
"${G[@]}" secrets add-iam-policy-binding "$SECRET" --member="serviceAccount:angkasa-dev-api@$PROJECT.iam.gserviceaccount.com" --role=roles/secretmanager.secretAccessor >/dev/null
echo "Firebase web API key configured in Secret Manager. No shell export required."
