# ANGKASA demo: Cloud Run deployment

Branch: `Angkasa_pipeline`. The web prototype is a static container on port 8080. It does not invoke Python OCR, connect to a membership database, authenticate end users at the app layer, or process payments. Cloud Run IAM restricts access initially.

## Provision once

Choose a billing-enabled GCP project and a Cloud Build service account. In Cloud Shell, substitute an actual project ID:

```sh
export PROJECT_ID="YOUR_GCP_PROJECT_ID"
export REGION="asia-southeast1"
gcloud config set project "$PROJECT_ID"
gcloud services enable run.googleapis.com artifactregistry.googleapis.com cloudbuild.googleapis.com
gcloud artifacts repositories create angkasa --repository-format=docker --location="$REGION" --description="ANGKASA container images"
gcloud iam service-accounts create angkasa-web-run --display-name="ANGKASA demo runtime"
```

Create the repository and runtime service account only if they do not already exist. Select the actual build service identity in Cloud Build (do not assume the legacy default). Grant it the required Cloud Run deployment permissions, Artifact Registry Writer on the repository, Logs Writer, and Service Account User on **only** the dedicated runtime identity. Configure build-source access as required. The static runtime identity itself needs no project data access. Prefer a dedicated build service account. Follow [Google's Cloud Build / Cloud Run setup](https://cloud.google.com/build/docs/deploying-builds/deploy-cloud-run).

## Cloud Build triggers

Connect GitHub repository `saravananmichel/source_angkasa`.

| Name | Event | Branch regex | Config file |
| --- | --- | --- | --- |
| `angkasa-web-validation` | Push (or PR to pipeline) | `^Angkasa_pipeline$` | `cloudbuild.validation.yaml` |
| `angkasa-dev-web-deploy` | Manual first; enable push only after validation | `^Angkasa_pipeline$` | `cloudbuild.yaml` |

Both configurations run JS smoke tests, Python syntax checks, build the web image, and exercise the running container. The deployment configuration only then pushes a uniquely tagged image and deploys it. Separate validation does not provision or deploy GCP resources.

## Run manually from the repository root

```sh
git clone https://github.com/saravananmichel/source_angkasa.git
cd source_angkasa
git checkout Angkasa_pipeline
gcloud builds submit --config=cloudbuild.validation.yaml --project="$PROJECT_ID" .
gcloud builds submit --config=cloudbuild.yaml --project="$PROJECT_ID" .
```

Run the second build only after the first succeeds, and after confirming the project, permissions and budget. Override substitutions in the deployment build if different names are needed: `_REGION`, `_AR_REPO`, `_SERVICE`, `_RUNTIME_SA`.

## Access and sanity check

Grant Cloud Run Invoker to the authorised demo presenter, scoped to this service. Keep the service IAM-protected; do not enable public access unless explicitly authorised. Get the deployed URL:

```sh
URL="$(gcloud run services describe angkasa-web --region="$REGION" --project="$PROJECT_ID" --format='value(status.url)')"
curl -H "Authorization: Bearer $(gcloud auth print-identity-token)" "$URL/healthz"
```

For interactive browser presentation with an authenticated account, launch the Cloud Run proxy from a machine with gcloud and an Invoker grant:

```sh
gcloud run services proxy angkasa-web --region="$REGION" --project="$PROJECT_ID"
```

Open the local URL printed by the proxy. Expect `OK` on `/healthz`, then test the sample OCR → review → declaration → submit → approve → directory flow.

Minimum instances are zero and maximum instances are two for the prototype; builds, registry storage, traffic and runtime may still incur charges. Review GCP pricing and configure budget alerts before deploying.

## Production backlog

Integrate V5 and a secure Python OCR API; add a real backend and PostgreSQL datastore, identity and role-based access, secure document storage, approval audit trail, verification rules and separate development/production environments. Do not upload or submit real applicant information through this prototype.
