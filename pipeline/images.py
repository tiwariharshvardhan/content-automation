import logging
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from google.genai import types

from .chunker import IMAGES_PER_BATCH, chunk
from .gcp import IMAGE_MODEL, client


def generate_image(prompt: str, path: Path, aspect: str = "9:16", size: str = "2K", tries: int = 5) -> Path:
    cfg = types.GenerateContentConfig(
        response_modalities=["IMAGE"], image_config=types.ImageConfig(aspect_ratio=aspect, image_size=size))
    for attempt in range(1, tries + 1):
        try:
            r = client().models.generate_content(model=IMAGE_MODEL, contents=prompt, config=cfg)
            parts = [p for p in (r.candidates[0].content.parts or []) if p.inline_data]
            if not parts:
                raise RuntimeError("no image in response (maybe blocked by safety filter)")
            path.write_bytes(parts[0].inline_data.data)
            return path
        except Exception as e:
            if attempt == tries:
                raise
            # 429 = project quota per minute; wait it out (15s, 30s, 60s, ...)
            wait = 15 * 2 ** (attempt - 1) if "429" in str(e) else 2
            logging.warning("image retry %d for %s in %ds: %s", attempt, path.name, wait, str(e)[:80])
            time.sleep(wait)


def generate_wallpapers(job_dir: Path, prompts: list[str]) -> tuple[list[Path], list[str]]:
    """Returns (files made, error messages). One failed wallpaper doesn't kill the rest."""
    out = job_dir / "wallpapers"
    out.mkdir(exist_ok=True)
    files, errors = [], []
    jobs = [(p, out / f"wallpaper_{i:02d}.png") for i, p in enumerate(prompts, 1)]
    for batch in chunk(jobs, IMAGES_PER_BATCH):
        with ThreadPoolExecutor(len(batch)) as pool:
            futures = [(path, pool.submit(generate_image, p, path)) for p, path in batch]
            for path, f in futures:
                try:
                    files.append(f.result())
                except Exception as e:
                    errors.append(f"{path.name}: {e}"[:200])
    return files, errors
