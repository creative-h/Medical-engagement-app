# GenAI-Powered Patient Engagement – Starter Kit

This repository contains the minimal backend pieces to kick-start your hackathon project on Google Cloud.

## Directory layout

```
backend/          FastAPI micro-service (deploy on Cloud Run)
ai_summarize/      Cloud Function that consumes Pub/Sub + Vertex AI
cloudbuild.yaml    CI/CD pipeline for the backend image → Cloud Run
```

## Prerequisites

1. **Google Cloud SDK** (`gcloud`) authenticated with your project.
2. Enable these APIs:
   * Cloud Run, Artifact Registry, Cloud Build, Cloud Functions, Pub/Sub,
     BigQuery, Vertex AI, Cloud Storage.
3. Create resources once:

```bash
PROJECT_ID=<your-project>
REGION=us-central1
BUCKET=patient-reports
TOPIC=report-uploaded

gsutil mb -p $PROJECT_ID -l $REGION gs://$BUCKET
 gcloud pubsub topics create $TOPIC
```

## 1 — Run FastAPI Locally

```bash
cd backend
python -m venv .venv && source .venv/bin/activate  # Windows: .venv\Scripts\Activate
pip install -r requirements.txt
uvicorn main:app --reload
```

Open <http://127.0.0.1:8000/docs> to explore Swagger.

## 2 — Deploy to Cloud Run via Cloud Build

```bash
gcloud builds submit --config cloudbuild.yaml --substitutions _REGION=us-central1
```
*After a few minutes, the service URL will be shown. Add your Identity Platform issuer as an authenticated caller.*

## 3 — Deploy Cloud Function

```bash
cd ai_summarize
gcloud functions deploy ai-summarize \
  --gen2 --runtime python311 --trigger-topic $TOPIC \
  --entry-point pubsub_entrypoint --region $REGION
```

## 4 — BigQuery Table & Row-Level Security

Create dataset/table once (edit dataset name if you changed it):

```bash
bq mk patient_app
bq query --use_legacy_sql=false < ../infra/bq_setup.sql   # Or paste the SQL below
```
```sql
CREATE TABLE patient_app.report_summaries (
  patient_id STRING,
  gcs_path   STRING,
  summary    STRING,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP()
);
```
Add policies as required.

---

### Next
* Wire Firebase Auth tokens into your frontend/mobile app.
* Expand endpoints for reminders/notifications.
* Add Terraform to automate infra.
