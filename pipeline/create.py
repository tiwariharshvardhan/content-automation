"""Create mode: any idea -> LLM writes better prompts -> images (Nano Banana) -> optional video (Omni).

No research and no explainer script: the LLM only turns what the user typed into strong prompts.
"""
from google.genai import types
from pydantic import BaseModel, Field

from .gcp import generate_text

MAX_IMAGES = 6


class Plan(BaseModel):
    title: str = Field(description="Short English title for the request")
    image_prompts: list[str] = Field(description="One detailed English image prompt per image the user wants")
    make_video: bool = Field(description="True only if the user asked for a video, clip, reel, animation or to convert the images to video")
    motion_prompts: list[str] = Field(description="If make_video: one prompt per image describing how that image comes alive (camera move, motion, light, ambient sound). Otherwise empty.")
    duration: int = Field(description="Video length per clip in seconds: 4, 6 or 8")


PROMPT = """You are the prompt writer for an image and video studio. The user types a rough idea
in Hindi, Hinglish or English. Turn it into production prompts that do exactly what they asked.

User idea: {idea}

Rules:
- Do what the user asked. Do not turn it into a facts, explainer or "why" video, and do not add a story they did not ask for.
- Count: make exactly as many images as the user asked for ("do" = 2, "teen" = 3, "ek" = 1). If they gave no number, make 2. Never more than {max_n}.
- Each image prompt is rich and specific: subject, pose, setting, composition for a vertical 9:16 phone frame,
  lighting, colour palette, lens and style. Keep one consistent style across the set; vary angle or scene between images.
- No text of any kind in the image: no words, letters, numbers, logos or watermarks.
- Religious and devotional subjects (for example Hindu deities like Lord Ganesha) are shown with respect and in their
  traditional iconography: correct attributes, calm and auspicious mood, nothing comic or distorted.
- make_video is true only if the user asked for a video, clip, reel, animation or "video conversion".
  Then write one motion prompt per image: gentle, believable motion that keeps the subject's look unchanged
  (slow camera push-in, flickering diya light, falling petals, drifting incense smoke), plus ambient sound. No narration, no on-screen text.
- duration: 8 unless the user asked for something shorter."""


def improve(idea: str) -> dict:
    r = generate_text(
        contents=PROMPT.format(idea=idea, max_n=MAX_IMAGES),
        config=types.GenerateContentConfig(response_mime_type="application/json", response_schema=Plan),
    )
    plan = Plan.model_validate_json(r.text).model_dump()
    return clean(plan)


def clean(plan: dict) -> dict:
    """Model output can drift: clamp counts and durations so later steps never break."""
    plan["image_prompts"] = [p for p in plan["image_prompts"] if p.strip()][:MAX_IMAGES]
    if not plan["image_prompts"]:
        raise ValueError("The prompt writer returned no image prompts, try rephrasing")
    n = len(plan["image_prompts"])
    if plan["make_video"]:
        motion = [p for p in plan["motion_prompts"] if p.strip()]
        motion += ["Slow cinematic camera push-in, soft natural motion, ambient sound."] * (n - len(motion))
        plan["motion_prompts"] = motion[:n]
    else:
        plan["motion_prompts"] = []
    if plan["duration"] not in (4, 6, 8):
        plan["duration"] = 8
    return plan
