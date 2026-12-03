import subprocess

from google.genai import types

from .gcp import TEXT_MODEL, client

PROMPT = ("Transcribe this Hindi/Hinglish/English voice note. Write it in Roman script (Hinglish), "
          "numbers as digits (e.g. 'teen wallpaper' -> '3 wallpaper'). Output only the text.")


def transcribe(audio: bytes) -> str:
    # Browsers record webm/mp4; normalise to ogg/opus which Gemini accepts
    ogg = subprocess.run(["ffmpeg", "-v", "error", "-i", "pipe:0", "-vn", "-c:a", "libopus", "-f", "ogg", "pipe:1"],
                         input=audio, capture_output=True, check=True, timeout=60).stdout
    r = client().models.generate_content(
        model=TEXT_MODEL, contents=[types.Part.from_bytes(data=ogg, mime_type="audio/ogg"), PROMPT])
    return r.text.strip()
