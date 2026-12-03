"""Milestone 1: verify Vertex AI auth + which Gemini / image / Veo models this project can use.

Usage:
  .venv/bin/python scripts/setup_check.py          # text + image (cents)
  .venv/bin/python scripts/setup_check.py --veo    # also one 4-sec Veo clip (~$2 on Standard)
"""
import os
import sys
import time
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()
OUT = Path("output/setup_check")
OUT.mkdir(parents=True, exist_ok=True)

# Confirmed on 2026-12-03 for project lokal-bot: first entry of each list works.
TEXT_MODELS = ["gemini-3-flash-preview", "gemini-3-flash", "gemini-2.5-flash"]
IMAGE_MODELS = ["gemini-3.1-flash-image", "gemini-3.1-flash-image-preview", "gemini-2.5-flash-image"]
VEO_MODELS = ["veo-3.1-generate-001", "veo-3.1-generate-preview", "veo-3.0-generate-001"]


def client(location=None):
    return genai.Client(
        vertexai=True,
        project=os.environ["GOOGLE_CLOUD_PROJECT"],
        location=location or os.environ.get("GOOGLE_CLOUD_LOCATION", "global"),
    )


def first_working(models, fn):
    for m in models:
        try:
            result = fn(m)
            print(f"  OK   {m}")
            return m, result
        except Exception as e:
            print(f"  FAIL {m}: {str(e)[:150]}")
    return None, None


def check_text(c):
    print("Text (Gemini + Google Search grounding):")
    cfg = types.GenerateContentConfig(tools=[types.Tool(google_search=types.GoogleSearch())])
    m, r = first_working(TEXT_MODELS, lambda m: c.models.generate_content(
        model=m, contents="Ek line mein Hinglish mein batao: aasmaan neela kyun dikhta hai?", config=cfg))
    if r:
        print("  ->", r.text.strip()[:200])
    return m


def check_image(c):
    print("Image (9:16):")
    cfg = types.GenerateContentConfig(
        response_modalities=["IMAGE"], image_config=types.ImageConfig(aspect_ratio="9:16"))

    def gen(m):
        r = c.models.generate_content(model=m, contents="Cinematic wallpaper: Indian village at sunrise, misty fields", config=cfg)
        parts = [p for p in r.candidates[0].content.parts if p.inline_data]
        assert parts, "no image in response"
        path = OUT / f"image_{m}.png"
        path.write_bytes(parts[0].inline_data.data)
        return path

    m, path = first_working(IMAGE_MODELS, gen)
    if path:
        print("  ->", path)
    return m


def check_veo(c):
    print("Veo (4 sec, 9:16, Hindi audio):")

    def gen(m):
        op = c.models.generate_videos(
            model=m,
            prompt='Close-up of a curious Indian kid looking at the blue sky. The kid says in Hindi: "Aasmaan neela kyun hota hai?"',
            config=types.GenerateVideosConfig(aspect_ratio="9:16", duration_seconds=4, number_of_videos=1, generate_audio=True),
        )
        while not op.done:
            time.sleep(10)
            op = c.operations.get(op)
        if op.error:
            raise RuntimeError(op.error)
        video = op.response.generated_videos[0].video
        assert video.video_bytes, f"no inline bytes (uri={video.uri}) - needs GCS output"
        path = OUT / f"veo_{m}.mp4"
        path.write_bytes(video.video_bytes)
        return path

    m, path = first_working(VEO_MODELS, gen)
    if path:
        print("  ->", path)
    return m


if __name__ == "__main__":
    c = client()
    found = {"text": check_text(c), "image": check_image(c)}
    if "--veo" in sys.argv:
        # Veo is regional, not on the global endpoint
        found["veo"] = check_veo(client("us-central1"))
    print("\nResult:", found)
    sys.exit(0 if all(found.values()) else 1)
