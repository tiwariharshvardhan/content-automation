import logging
import os
import random
import threading
import time
from functools import cache

from dotenv import load_dotenv
from google import genai

load_dotenv(".env")

# Text: research + prompt/script writing (the LLM between your idea and the media models)
TEXT_MODEL = "gemini-3-flash-preview"
# Images: Nano Banana 2.1 (fastest image model on Vertex, generateContent)
IMAGE_MODEL = "gemini-nano-banana-2.1"
# Video: Omni 1.2 Flash (Interactions API only, not generateContent)
VIDEO_MODEL = "gemini-omni-1.2-flash"


_lock = threading.Lock()


def generate_text(tries: int = 6, **kwargs):
    """models.generate_content on the text model with a long backoff on 429 (shared project quota)."""
    for attempt in range(1, tries + 1):
        try:
            return client().models.generate_content(model=TEXT_MODEL, **kwargs)
        except Exception as e:
            if "429" not in str(e) or attempt == tries:
                raise
            wait = min(30, 5 * 2 ** (attempt - 1)) + random.uniform(0, 3)  # 5, 10, 20, 30, 30 s
            logging.warning("text model 429, retry %d in %.0fs", attempt, wait)
            time.sleep(wait)


def client(location: str | None = None) -> genai.Client:
    # One shared Client per location: a throwaway Client gets garbage-collected and
    # closes its HTTP session mid-call. Lock so parallel threads don't each build one.
    with _lock:
        return _client(location)


@cache
def _client(location: str | None) -> genai.Client:
    # Gemini, Nano Banana and Omni all run on "global"
    return genai.Client(
        vertexai=True,
        project=os.environ["GOOGLE_CLOUD_PROJECT"],
        location=location or os.environ.get("GOOGLE_CLOUD_LOCATION", "global"),
    )
