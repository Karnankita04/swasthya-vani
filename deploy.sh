#!/usr/bin/env bash
# Deploy SwasthyaVani AI orchestrator to Cloud Run (us-central1).
set -euo pipefail

PROJECT_ID="${GOOGLE_CLOUD_PROJECT:?export GOOGLE_CLOUD_PROJECT=<your-project>}"
REGION="${REGION:-us-central1}"   # e.g. REGION=asia-south1 ./deploy.sh  (faster from India)
SERVICE="swasthyavani-ai"
SA="${SERVICE}-sa@${PROJECT_ID}.iam.gserviceaccount.com"

gcloud config set project "$PROJECT_ID"
gcloud services enable run.googleapis.com aiplatform.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com

# Least-privilege identity for calling Vertex AI (no API keys in the container).
gcloud iam service-accounts describe "$SA" >/dev/null 2>&1 || \
  gcloud iam service-accounts create "${SERVICE}-sa" --display-name "SwasthyaVani AI runtime"
# A brand-new service account can take a few seconds to become visible to IAM, so retry.
for i in 1 2 3 4 5 6; do
  gcloud projects add-iam-policy-binding "$PROJECT_ID" \
    --member "serviceAccount:${SA}" --role roles/aiplatform.user --condition=None >/dev/null 2>&1 && break
  echo "Waiting for service account to propagate ($i/6)..."; sleep 10
done

# max-instances=1: calls and nurse hand-offs live in one process's memory, so the patient and the nurse must hit the same instance.
# WebSockets work natively on Cloud Run. Session affinity + long timeout keep calls on one instance;
# min-instances=1 avoids cold start during the demo; concurrency is modest since each call is a live stream.
gcloud run deploy "$SERVICE" \
  --source . \
  --region "$REGION" \
  --service-account "$SA" \
  --allow-unauthenticated \
  --timeout 3600 \
  --session-affinity \
  --min-instances 1 \
  --max-instances 1 \
  --concurrency 20 \
  --cpu 2 --memory 1Gi --cpu-boost --no-cpu-throttling \
  --set-env-vars "GOOGLE_CLOUD_PROJECT=${PROJECT_ID},GOOGLE_CLOUD_LOCATION=${REGION},SWASTHYA_MODEL=${SWASTHYA_MODEL:-gemini-3.8-live},SWASTHYA_VOICE=${SWASTHYA_VOICE:-Despina}"

URL=$(gcloud run services describe "$SERVICE" --region "$REGION" --format 'value(status.url)')
echo "Deployed. WebSocket endpoint: ${URL/https:/wss:}"
