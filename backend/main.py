from fastapi import FastAPI, Depends, File, UploadFile, HTTPException
from google.cloud import bigquery, storage, pubsub_v1
from google.oauth2 import id_token
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
import vertexai

# ======= CONFIG =======
PROJECT_ID = "YOUR_GCP_PROJECT"  # TODO: replace with your GCP project id
BQ_DATASET = "patient_app"
REPORT_BUCKET = "patient-reports"
TOPIC = "report-uploaded"
LOCATION = "us-central1"  # Adjust if needed
# =======================

app = FastAPI(title="Patient Engagement API", version="0.1")

auth_scheme = HTTPBearer()

def verify_token(creds: HTTPAuthorizationCredentials = Depends(auth_scheme)):
    """Verify Firebase/Identity Platform ID token passed in Authorization header."""
    try:
        id_token.verify_oauth2_token(
            creds.credentials,
            request=None,  # Cloud Run will provide context in production
            audience=PROJECT_ID,
        )
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid or expired token")


@app.post("/reports/upload", dependencies=[Depends(verify_token)])
async def upload_report(file: UploadFile = File(...), patient_id: str = ""):
    """Upload a health report to GCS and notify a Pub/Sub topic for AI summarization."""
    storage_client = storage.Client()
    bucket = storage_client.bucket(REPORT_BUCKET)
    blob_path = f"{patient_id}/{file.filename}"
    blob = bucket.blob(blob_path)
    blob.upload_from_file(file.file, content_type=file.content_type)

    publisher = pubsub_v1.PublisherClient()
    topic_path = publisher.topic_path(PROJECT_ID, TOPIC)
    publisher.publish(topic_path, blob_path.encode(), patient_id=patient_id)

    return {"status": "uploaded", "gcs_path": blob_path}


@app.get("/patients/{patient_id}", dependencies=[Depends(verify_token)])
def get_patient(patient_id: str):
    """Return patient profile and latest AI insights from BigQuery."""
    bq = bigquery.Client()
    sql = f"""
        SELECT *
        FROM `{PROJECT_ID}.{BQ_DATASET}.patient_view`
        WHERE patient_id=@pid
        ORDER BY updated_at DESC
        LIMIT 1
    """
    job = bq.query(
        sql,
        job_config=bigquery.QueryJobConfig(
            query_parameters=[bigquery.ScalarQueryParameter("pid", "STRING", patient_id)]
        ),
    )
    rows = [dict(r) for r in job]
    if not rows:
        raise HTTPException(status_code=404, detail="Patient not found")
    return rows[0]


@app.post("/query/nl", dependencies=[Depends(verify_token)])
def nl_query(question: str):
    """Translate natural-language question to SQL via Vertex AI and return query result."""
    vertexai.init(project=PROJECT_ID, location=LOCATION)
    model = vertexai.preview.language_models.TextGenerationModel.from_pretrained("text-bison")

    prompt = (
        "Convert the following question to a BigQuery SQL query over the table "
        f"`{PROJECT_ID}.{BQ_DATASET}.patient_view`. Respond with SQL only:\n\n"
        f"Question: {question}"
    )
    sql = model.predict(prompt, temperature=0.2, max_output_tokens=256).text.strip().strip("`")

    bq = bigquery.Client()
    rows = [dict(r) for r in bq.query(sql)]
    return {"sql": sql, "rows": rows}
