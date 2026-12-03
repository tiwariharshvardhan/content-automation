import logging
import random
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from google.genai import types

from .chunker import IMAGES_PER_BATCH
from .gcp import IMAGE_MODEL, client

# Every flow (Create, wallpapers, scene frames) shares this cap, so jobs don't flood the per-minute quota together
SLOTS = threading.BoundedSemaphore(IMAGES_PER_BATCH)


def generate_image(prompt: str, path: Path, aspect: str = "9:16", size: str = "2K",
                   ref: bytes | None = None, tries: int = 7, on_start=None) -> Path:
    """ref: an earlier image to copy characters/style from (keeps video scenes consistent).
    on_start: called once when this image first gets a slot (drives the progress bar)."""
    cfg = types.GenerateContentConfig(
        response_modalities=["IMAGE"], image_config=types.ImageConfig(aspect_ratio=aspect, image_size=size))
    contents = [types.Part.from_bytes(data=ref, mime_type="image/png"),
                "Use the same characters, look and visual style as this reference image. New scene: " + prompt] if ref else prompt
    for attempt in range(1, tries + 1):
        try:
            with SLOTS:  # released during the backoff sleep so other images keep going
                if on_start and attempt == 1:
                    on_start()
                r = client().models.generate_content(model=IMAGE_MODEL, contents=contents, config=cfg)
            parts = [p for p in (r.candidates[0].content.parts or []) if p.inline_data]
            if not parts:
                raise RuntimeError("no image in response (maybe blocked by safety filter)")
            path.write_bytes(parts[0].inline_data.data)
            return path
        except Exception as e:
            if attempt == tries:
                raise
            # 429 = per-minute quota: short jittered waits (5, 10, 20, 30, 30 s) recover as soon as it frees up
            wait = min(30, 5 * 2 ** (attempt - 1)) + random.uniform(0, 3) if "429" in str(e) else 2
            logging.warning("image retry %d for %s in %.0fs: %s", attempt, path.name, wait, str(e)[:80])
            time.sleep(wait)


def generate_many(jobs: list[tuple[str, Path]], size: str = "2K", ref: bytes | None = None) -> tuple[list[Path], list[str]]:
    """Returns (files made, error messages). One failed image doesn't kill the rest."""
    files, errors = [], []
    if not jobs:
        return files, errors
    # Up to IMAGES_PER_BATCH at once; the next image starts as soon as any slot frees up
    with ThreadPoolExecutor(min(IMAGES_PER_BATCH, len(jobs))) as pool:
        futures = [(path, pool.submit(generate_image, p, path, size=size, ref=ref)) for p, path in jobs]
        for path, f in futures:
            try:
                files.append(f.result())
            except Exception as e:
                errors.append(f"{path.name}: {e}"[:200])
    return files, errors


def generate_wallpapers(job_dir: Path, prompts: list[str]) -> tuple[list[Path], list[str]]:
    out = job_dir / "wallpapers"
    out.mkdir(exist_ok=True)
    return generate_many([(p, out / f"wallpaper_{i:02d}.png") for i, p in enumerate(prompts, 1)])


def scene_prompt(script: dict, i: int) -> str:
    sc = script["scenes"][i]
    return ("Vertical 9:16 film still. Absolutely no text anywhere: no letters, words, numbers, labels, "
            "signs, clocks, UI, buttons or logos. "
            f"Style: {script['style']}. Characters: {script['characters'] or 'none'}. Scene: {sc['visual_prompt']}")


def scene_path(job_dir: Path, i: int) -> Path:
    return job_dir / "scenes" / f"scene_{i + 1:02d}.png"


def generate_scenes(job_dir: Path, script: dict, only: int | None = None, note: str = "") -> list[str]:
    """Keyframe per scene (1K is plenty: clips render at 720p). Scene 1 is made first and used as the
    reference for the rest so characters/style match. only=i redoes one scene. Returns errors."""
    (job_dir / "scenes").mkdir(exist_ok=True)
    extra = f" Extra direction: {note}" if note else ""
    first = scene_path(job_dir, 0)
    if only is None or only == 0:
        _, errors = generate_many([(scene_prompt(script, 0) + extra, first)], size="1K")
        if errors or only == 0:
            return errors
    ref = first.read_bytes() if first.exists() else None
    todo = [only] if only is not None else range(1, len(script["scenes"]))
    _, errors = generate_many([(scene_prompt(script, i) + extra, scene_path(job_dir, i)) for i in todo], size="1K", ref=ref)
    return errors
