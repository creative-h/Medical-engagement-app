import base64
import os
from google.cloud import storage, bigquery
import vertexai
from vertexai.preview.language_models import TextGenerationModel

PROJECT_ID = os.getenv("GCP_PROJECT") or os.getenv("PROJECT_ID", "YOUR_GCP_PROJECT")
DATASET = "patient_app"
TABLE = "report_summaries"
BUCKET = "patient-reports"
LOCATION = "us-central1"

# Init Vertex AI once per cold start
vertexai.init(project=PROJECT_ID, location=LOCATION)
model = TextGenerationModel.from_pretrained("text-bison")


def pubsub_entrypoint(event, _context):
    """Triggered by Pub/Sub when a new report is uploaded."""
    patient_id = event["attributes"].get("patient_id")
    gcs_path = base64.b64decode(event["data"]).decode()

    storage_client = storage.Client()
    bucket = storage_client.bucket(BUCKET)
    blob = bucket.blob(gcs_path)
    report_text = blob.download_as_text(max_bytes=30000)

    prompt = (
        "Summarize the following medical report for a doctor. Highlight any critical findings.\n\n"
        f"{report_text}"
    )
    summary = model.predict(prompt, temperature=0.2, max_output_tokens=512).text

    row = {
        "patient_id": patient_id,
        "gcs_path": gcs_path,
        "summary": summary,
    }
    bq = bigquery.Client()
    table_ref = f"{PROJECT_ID}.{DATASET}.{TABLE}"
    errors = bq.insert_rows_json(table_ref, [row])
    if errors:
        raise RuntimeError(f"BigQuery insertion errors: {errors}")
