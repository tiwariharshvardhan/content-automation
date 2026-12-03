import os
from functools import cache

from dotenv import load_dotenv
from google import genai

load_dotenv(".env")

# Confirmed working in scripts/setup_check.py (2026-12-03)
TEXT_MODEL = "gemini-3-flash-preview"
IMAGE_MODEL = "gemini-3.1-flash-image"
VEO_MODEL = "veo-3.1-generate-001"


# cached: a throwaway Client gets garbage-collected and closes its HTTP session mid-call
@cache
def client(location: str | None = None) -> genai.Client:
    # Gemini lives on "global"; Veo needs a region like us-central1
    return genai.Client(
        vertexai=True,
        project=os.environ["GOOGLE_CLOUD_PROJECT"],
        location=location or os.environ.get("GOOGLE_CLOUD_LOCATION", "global"),
    )
