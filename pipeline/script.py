"""Research notes -> video script / wallpaper prompts (JSON)."""
import json
from google.genai import types
from pydantic import BaseModel, Field

from .gcp import TEXT_MODEL, client

MAX_SECONDS = 32  # 4 clips x 8 sec


class Scene(BaseModel):
    visual_prompt: str = Field(description="English prompt for Veo: subject, action, camera, lighting. Must repeat the style and character descriptions. Purely visual: never describe text, words, labels, numbers, clocks, signs, screens with writing, buttons or UI.")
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


class WallpaperSet(BaseModel):
    title: str
    style: str = Field(description="One visual style shared by all wallpapers")
    wallpaper_prompts: list[str]


WALL_PROMPT = """Create phone wallpaper (9:16) image prompts for this topic.

Topic / request: {topic}

Research notes:
{notes}

Rules:
- Exactly {n_wall} wallpaper_prompts, each a different scene/angle.
- Stunning, detailed, text-free, same style for all.
{feedback}"""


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
- visual_prompt is purely visual. NO text of any kind in the scene: no words, labels, numbers,
  digital clocks, warning signs, charts, screens with writing, subscribe buttons or logos.
  Show ideas through objects, action and light instead (e.g. a glowing brain, not the word "Adenosine").
  A "subscribe" call-to-action goes only in narration, never in the visual.
- Exactly {n_wall} wallpaper_prompts: stunning, text-free, related to the topic.
{feedback}"""


def write_script(topic: str, notes: str, n_wallpapers: int, mode: str = "both",
                 previous: dict | None = None, feedback: str | None = None) -> dict:
    fb = ""
    if previous and feedback:
        fb = f"\nRevise this previous version:\n{json.dumps(previous, ensure_ascii=False)}\nUser feedback: {feedback}"
    schema, prompt = (WallpaperSet, WALL_PROMPT) if mode == "wallpaper" else (Script, PROMPT)
    r = client().models.generate_content(
        model=TEXT_MODEL,
        contents=prompt.format(topic=topic, notes=notes, max_s=MAX_SECONDS, n_wall=n_wallpapers, feedback=fb),
        config=types.GenerateContentConfig(response_mime_type="application/json", response_schema=schema),
    )
    script = schema.model_validate_json(r.text).model_dump()
    if n_wallpapers == 0:  # model ignores "exactly 0", so drop them here
        script["wallpaper_prompts"] = []
    problems = validate(script, n_wallpapers)
    if problems:
        raise ValueError(f"Bad script from model: {problems}")
    return script


def validate(script: dict, n_wallpapers: int) -> list[str]:
    problems = [] if len(script["wallpaper_prompts"]) == n_wallpapers else [
        f"{len(script['wallpaper_prompts'])} wallpaper prompts, wanted {n_wallpapers}"]
    if "scenes" not in script:  # wallpaper-only
        return problems
    problems += [f"scene {i + 1} duration {s['duration']} not 4/6/8" for i, s in enumerate(script["scenes"]) if s["duration"] not in (4, 6, 8)]
    total = sum(s["duration"] for s in script["scenes"])
    if not 15 <= total <= MAX_SECONDS:
        problems.append(f"total duration {total}s not in 15-{MAX_SECONDS}")
    return problems
