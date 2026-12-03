import logging
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from google.genai import types

from .chunker import VEO_PER_BATCH, chunk
from .gcp import VEO_MODEL, client
from .images import scene_path

VEO_LOCATION = "us-central1"  # Veo is regional, not on "global"
POLL_SECONDS = 10
MAX_WAIT = 15 * 60


def clip_path(job_dir: Path, i: int) -> Path:
    return job_dir / "clips" / f"clip_{i + 1:02d}.mp4"


def clip_prompt(script: dict, i: int) -> str:
    sc = script["scenes"][i]
    who = "The character in the scene says" if script["characters"] else "A warm Hindi voice-over narrator says"
    return (f"{sc['visual_prompt']} "  # visual_prompt already repeats the style
            f'{who}, clearly in Hindi: "{sc["narration"]}" '
            "Natural ambient sound. No subtitles, no on-screen text.")


def generate_clip(job_dir: Path, script: dict, i: int, tries: int = 4) -> Path:
    sc = script["scenes"][i]
    out = clip_path(job_dir, i)
    out.parent.mkdir(exist_ok=True)
    image = types.Image(image_bytes=scene_path(job_dir, i).read_bytes(), mime_type="image/png")
    cfg = types.GenerateVideosConfig(
        aspect_ratio="9:16", duration_seconds=sc["duration"], number_of_videos=1, generate_audio=True,
        person_generation="allow_adult", negative_prompt="text, subtitles, captions, watermark, logo")
    for attempt in range(1, tries + 1):
        try:
            c = client(VEO_LOCATION)
            op = c.models.generate_videos(model=VEO_MODEL, prompt=clip_prompt(script, i), image=image, config=cfg)
            start = time.time()
            while not op.done:
                if time.time() - start > MAX_WAIT:
                    raise TimeoutError("Veo took more than 15 min")
                time.sleep(POLL_SECONDS)
                op = c.operations.get(op)
            if op.error:
                raise RuntimeError(op.error.get("message", op.error) if isinstance(op.error, dict) else op.error)
            vids = (op.response.generated_videos or []) if op.response else []
            if not vids or not vids[0].video.video_bytes:
                # usually the safety filter; response says why
                raise RuntimeError(f"no video returned: {getattr(op.response, 'rai_media_filtered_reasons', None)}")
            video = vids[0].video.video_bytes
            break
        except Exception as e:
            if attempt == tries:
                raise
            wait = 30 * 2 ** (attempt - 1) if "429" in str(e) else 5
            logging.warning("veo retry %d for %s in %ds: %s", attempt, out.name, wait, str(e)[:120])
            time.sleep(wait)
    # Outside the retry loop: a local write error must never trigger another paid Veo call
    out.write_bytes(video)
    return out


def generate_clips(job_dir: Path, script: dict, only: list[int] | None = None) -> list[str]:
    """All clips (or only these indexes), VEO_PER_BATCH at a time. Returns error messages."""
    (job_dir / "clips").mkdir(exist_ok=True)
    todo = only if only is not None else list(range(len(script["scenes"])))
    errors = []
    for batch in chunk(todo, VEO_PER_BATCH):
        with ThreadPoolExecutor(len(batch)) as pool:
            futures = [(i, pool.submit(generate_clip, job_dir, script, i)) for i in batch]
            for i, f in futures:
                try:
                    f.result()
                except Exception as e:
                    errors.append(f"clip_{i + 1:02d}: {e}"[:300])
    return errors
