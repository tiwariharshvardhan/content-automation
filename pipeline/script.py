"""Topic -> research -> script JSON, saved as output/<job_id>/job.json.

Usage: .venv/bin/python -m pipeline.script "aasmaan neela kyun hai" --wallpapers 6
"""
import argparse
import json
import re
import time
from pathlib import Path
from google.genai import types
from pydantic import BaseModel, Field

from .gcp import TEXT_MODEL, client
from .research import research

MAX_SECONDS = 32  # 4 clips x 8 sec


class Scene(BaseModel):
    visual_prompt: str = Field(description="English prompt for Veo: subject, action, camera, lighting. Must repeat the style and character descriptions.")
    duration: int = Field(description="Clip length in seconds: 4, 6 or 8 only")  # Gemini schema rejects int enums
    narration: str = Field(description="Hindi/Hinglish line spoken in this clip, in Devanagari. Must fit in the duration (about 2.5 words per second).")
    caption: str = Field(description="Short on-screen caption, Hinglish in Roman script")


class Script(BaseModel):
    title: str
    hook: str
    style: str = Field(description="One visual style for all scenes, e.g. 'photorealistic cinematic, warm light'")
    characters: str = Field(description="Exact look of any recurring character, repeated in every scene prompt. Empty if none.")
    scenes: list[Scene]
    wallpaper_prompts: list[str]


PROMPT = """You write scripts for Hindi/Hinglish YouTube Shorts (9:16) in the
"aisa kyun hota hai" facts/story style. Each scene becomes one Veo AI video clip
with its own audio, so the narration is spoken inside the clip.

Topic: {topic}

Research notes:
{notes}

Rules:
- 3 or 4 scenes, total duration 15-{max_s} seconds. Scene 1 is the hook.
- Only use facts from the research notes.
- Narration in natural spoken Hindi (Devanagari), short enough for the clip.
- Same style and characters in every visual_prompt so clips look like one video.
- Exactly {n_wall} wallpaper_prompts: stunning, text-free, related to the topic.
{feedback}"""


def write_script(topic: str, notes: str, n_wallpapers: int, previous: dict | None = None, feedback: str | None = None) -> dict:
    fb = ""
    if previous and feedback:
        fb = f"\nRevise this previous script:\n{json.dumps(previous, ensure_ascii=False)}\nUser feedback: {feedback}"
    r = client().models.generate_content(
        model=TEXT_MODEL,
        contents=PROMPT.format(topic=topic, notes=notes, max_s=MAX_SECONDS, n_wall=n_wallpapers, feedback=fb),
        config=types.GenerateContentConfig(response_mime_type="application/json", response_schema=Script),
    )
    script = Script.model_validate_json(r.text).model_dump()
    problems = validate(script, n_wallpapers)
    if problems:
        raise ValueError(f"Bad script from model: {problems}")
    return script


def validate(script: dict, n_wallpapers: int) -> list[str]:
    problems = [f"scene {i + 1} duration {s['duration']} not 4/6/8" for i, s in enumerate(script["scenes"]) if s["duration"] not in (4, 6, 8)]
    total = sum(s["duration"] for s in script["scenes"])
    if not 15 <= total <= MAX_SECONDS:
        problems.append(f"total duration {total}s not in 15-{MAX_SECONDS}")
    if len(script["wallpaper_prompts"]) != n_wallpapers:
        problems.append(f"{len(script['wallpaper_prompts'])} wallpaper prompts, wanted {n_wallpapers}")
    return problems


def new_job(topic: str, n_wallpapers: int) -> Path:
    slug = re.sub(r"[^a-z0-9]+", "-", topic.lower()).strip("-")[:40] or "job"
    job_dir = Path("output") / f"{time.strftime('%Y%m%d-%H%M%S')}-{slug}"
    job_dir.mkdir(parents=True)
    res = research(topic)
    job = {
        "topic": topic,
        "wallpapers": n_wallpapers,
        "status": "script_review",
        "research": res,
        "script": write_script(topic, res["notes"], n_wallpapers),
    }
    save_job(job_dir, job)
    return job_dir


def load_job(job_dir: Path) -> dict:
    return json.loads((job_dir / "job.json").read_text())


def save_job(job_dir: Path, job: dict) -> None:
    (job_dir / "job.json").write_text(json.dumps(job, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("topic")
    p.add_argument("--wallpapers", type=int, default=4)
    a = p.parse_args()
    d = new_job(a.topic, a.wallpapers)
    print(d / "job.json")
