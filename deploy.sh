#!/bin/sh
# Build + deploy to Cloud Run. Bucket lokal-bot-content is mounted at /app/output.
# Take the site down after the demo:  gcloud run services delete content-automation --region us-central1
set -e
"${GCLOUD:-$HOME/google-cloud-sdk/bin/gcloud}" run deploy content-automation --source . --region us-central1 \
  --service-account harshvardhan@lokal-bot.iam.gserviceaccount.com \
  --allow-unauthenticated --no-cpu-throttling --min-instances 1 --max-instances 1 \
  --cpu 2 --memory 2Gi --timeout 3600 \
  --set-env-vars GOOGLE_CLOUD_PROJECT=lokal-bot,GOOGLE_CLOUD_LOCATION=global \
  --add-volume name=out,type=cloud-storage,bucket=lokal-bot-content \
  --add-volume-mount volume=out,mount-path=/app/output \
  --quiet
