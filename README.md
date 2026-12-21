# ANGKASA Membership 360

An interactive prototype of cooperative membership management for ANGKASA, with the supplied branding, a common membership workflow, online registration and OCR review.

## Run the prototype

Requires Python 3 for the local web server:

```sh
python -m http.server 8080 --directory web
```

Open http://localhost:8080.

## Demo workflow

1. Open Document AI / OCR and choose **Run Sample Extraction**.
2. Choose **Review Full Application**, review the four tabs and verify lookup mappings.
3. Confirm the demonstration declaration, then submit for approval.
4. In Applications, open the record and approve it. It appears in the Cooperative Directory.

The prototype runs in the browser with synthetic data and local storage. OCR is simulated using supplied test values, attachment metadata stays local, and there is no live payment, approval service, shared database or authentication. Do not enter real applicant records or identifiers. The payment and documents tabs are based on the sample paper form, with online screen details awaiting confirmation. State/zone and additional designation values are provisional.

## OCR foundation

The supplied `ocr/document_ai_v6.py` handles classification, template detection and structured extraction orchestration. Install its Python dependencies using:

```sh
python -m pip install -r ocr/requirements.txt
```

Install Tesseract separately (English and Malay language data recommended). The existing V5 parser `angkasa_ocr_v5.py` is not present in this repository yet. Structured ANGKASA extraction requires that parser; the web demo does not call it.

## Checks

```sh
node --check web/app.js
node tests/demo-smoke.cjs
python -m py_compile ocr/document_ai_v6.py
```

The logo and one synthetic preview page are included for demonstration. The original three-page PDF, personal records and deployment credentials are excluded.

## GCP hosting

The `Angkasa_pipeline` branch includes `Dockerfile`, `cloudbuild.validation.yaml` and `cloudbuild.yaml` for Cloud Run. See [GCP deployment guide](deploy/GCP.md) for provisioning, trigger configuration, security and sanity checks. Deployment uses a dedicated runtime service identity and authenticated access by default.
