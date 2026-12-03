import base64
import logging
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .chunker import VIDEO_PER_BATCH, chunk
from .gcp import VIDEO_MODEL, client
from .images import scene_path

POLL_SECONDS = 10
MAX_WAIT = 15 * 60
DONE = {"completed", "failed", "cancelled", "incomplete"}


def clip_path(job_dir: Path, i: int) -> Path:
    return job_dir / "clips" / f"clip_{i + 1:02d}.mp4"


def clip_prompt(script: dict, i: int) -> str:
    sc = script["scenes"][i]
    who = "The character in the scene says" if script["characters"] else "A warm Hindi voice-over narrator says"
    return (f"{sc['visual_prompt']} "  # visual_prompt already repeats the style
            f'{who}, clearly in Hindi: "{sc["narration"]}" '
            "Natural ambient sound. No subtitles, no on-screen text, no captions, no watermark, no logo.")


def _video_bytes(interaction) -> bytes:
    v = interaction.output_video
    if not v or not v.data:
        raise RuntimeError("no video returned (maybe blocked by safety filter)")
    return v.data if isinstance(v.data, bytes) else base64.b64decode(v.data)


def animate(image: bytes, prompt: str, duration: int, out: Path, tries: int = 4) -> Path:
    """Omni 1.2 Flash, image-to-video: the image is the first frame of the clip."""
    out.parent.mkdir(exist_ok=True)
    request = dict(
        model=VIDEO_MODEL,
        input=[{"type": "image", "data": base64.b64encode(image).decode(), "mime_type": "image/png"},
               {"type": "text", "text": prompt}],
        generation_config={"video_config": {"task": "image_to_video"}},
        response_format={"type": "video", "aspect_ratio": "9:16", "duration": f"{duration}s",
                         "resolution": "720p", "delivery": "inline"},
        background=True,
    )
    for attempt in range(1, tries + 1):
        try:
            c = client()
            it = c.interactions.create(**request)
            start = time.time()
            while it.status not in DONE:
                if time.time() - start > MAX_WAIT:
                    raise TimeoutError("video took more than 15 min")
                time.sleep(POLL_SECONDS)
                it = c.interactions.get(it.id)
            if it.status != "completed":
                why = "; ".join(getattr(e, "message", None) or str(e) for e in (it.errors or []))
                raise RuntimeError(f"video {it.status}: {why or 'no reason given'}")
            video = _video_bytes(it)
            break
        except Exception as e:
            if attempt == tries:
                raise
            wait = 30 * 2 ** (attempt - 1) if "429" in str(e) else 5
            logging.warning("video retry %d for %s in %ds: %s", attempt, out.name, wait, str(e)[:120])
            time.sleep(wait)
    # Outside the retry loop: a local write error must never trigger another paid video call
    out.write_bytes(video)
    return out


def generate_clip(job_dir: Path, script: dict, i: int) -> Path:
    """Explainer flow: the approved scene frame becomes clip i."""
    return animate(scene_path(job_dir, i).read_bytes(), clip_prompt(script, i),
                   script["scenes"][i]["duration"], clip_path(job_dir, i))


def _run_batches(work: list[tuple[int, callable]]) -> list[str]:
    errors = []
    for batch in chunk(work, VIDEO_PER_BATCH):
        with ThreadPoolExecutor(len(batch)) as pool:
            futures = [(i, pool.submit(fn)) for i, fn in batch]
            for i, f in futures:
                try:
                    f.result()
                except Exception as e:
                    errors.append(f"clip_{i + 1:02d}: {e}"[:300])
    return errors


def animate_images(job_dir: Path, images: list[Path], prompts: list[str], duration: int) -> list[str]:
    """Create flow: one clip per generated image. Returns error messages."""
    work = [(i, lambda img=img, p=p, i=i: animate(img.read_bytes(), p + " No subtitles, no on-screen text, no watermark.",
                                                  duration, clip_path(job_dir, i)))
            for i, (img, p) in enumerate(zip(images, prompts))]
    return _run_batches(work)


def generate_clips(job_dir: Path, script: dict, only: list[int] | None = None) -> list[str]:
    """All clips (or only these indexes), VIDEO_PER_BATCH at a time. Returns error messages."""
    (job_dir / "clips").mkdir(exist_ok=True)
    todo = only if only is not None else list(range(len(script["scenes"])))
    return _run_batches([(i, lambda i=i: generate_clip(job_dir, script, i)) for i in todo])
