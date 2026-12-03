"""Job lifecycle. State lives in OUTPUT/<job_id>/job.json (on Cloud Run OUTPUT is a mounted bucket).

Status flow:
  wallpaper: researching -> writing -> making_wallpapers -> done
  video/both: researching -> writing -> script_review -> (edit: revising -> script_review)
              -> making_scenes -> scene_review -> (redo N: making_scenes -> scene_review)
              -> making_clips -> clips_done (retry missing: making_clips -> clips_done) | rejected
  any step can end in: error
"""
import json
import logging
import os
import re
import secrets
import threading
import time
from pathlib import Path

from .images import generate_scenes, generate_wallpapers
from .video import clip_path, generate_clips
from .request import parse_request
from .research import research
from .script import write_script

OUTPUT = Path(os.environ.get("OUTPUT_DIR", "output"))
MAX_ACTIVE = 3  # public demo link: cap parallel background jobs
MAX_VIDEOS_PER_DAY = 5  # Veo Standard is ~$13-19 per short; site-wide cap for the public link
USAGE = OUTPUT / "_usage.json"
JOB_ID = re.compile(r"^\d{8}-\d{6}-[a-z0-9-]{1,40}-[0-9a-f]{4}$")

_lock = threading.Lock()
_active: set[str] = set()


class Busy(Exception):
    pass


def job_dir(job_id: str) -> Path:
    # job_id comes from URLs: only accept our own format, never a path
    if not JOB_ID.match(job_id) or not (OUTPUT / job_id / "job.json").exists():
        raise KeyError(job_id)
    return OUTPUT / job_id


def load(job_id: str) -> dict:
    return json.loads((job_dir(job_id) / "job.json").read_text())


def _save(d: Path, job: dict) -> None:
    tmp = d / "job.json.tmp"  # write+rename so a poll never reads half a file
    tmp.write_text(json.dumps(job, ensure_ascii=False, indent=2))
    tmp.replace(d / "job.json")


def update(job_id: str, **fields) -> dict:
    with _lock:  # background thread and API requests both write the same file
        job = load(job_id)
        job.update(fields)
        _save(job_dir(job_id), job)
        return job


def _run_bg(job_id: str, fn, *args) -> None:
    with _lock:
        if len(_active) >= MAX_ACTIVE:
            raise Busy()
        _active.add(job_id)

    def run():
        try:
            fn(job_id, *args)
        except Exception as e:
            logging.exception("job %s failed", job_id)
            update(job_id, status="error", error=str(e)[:500])
        finally:
            with _lock:
                _active.discard(job_id)

    threading.Thread(target=run, daemon=True).start()


def create(text: str, mode: str) -> str:
    """mode comes from the page's Photo/Video dropdown: 'wallpaper' or 'video'. Text only gives topic + photo count."""
    if mode not in ("wallpaper", "video"):
        raise ValueError("Photo ya Video chuno")
    topic, _, n = parse_request(text)
    if mode == "video":
        n = 0
    if not topic:
        raise ValueError("Topic batao")
    slug = re.sub(r"[^a-z0-9]+", "-", topic.lower()).strip("-")[:40] or "job"
    job_id = f"{time.strftime('%Y%m%d-%H%M%S')}-{slug}-{secrets.token_hex(2)}"
    d = OUTPUT / job_id
    d.mkdir(parents=True)
    _save(d, {"request": text, "topic": topic, "mode": mode, "wallpapers": n, "status": "researching"})
    try:
        _run_bg(job_id, _start)
    except Busy:
        update(job_id, status="error", error="Server busy, thodi der baad try karo")
        raise
    return job_id


def _start(job_id: str) -> None:
    job = load(job_id)
    res = research(job["topic"])
    update(job_id, research=res, status="writing")
    script = write_script(job["topic"], res["notes"], job["wallpapers"], job["mode"])
    if job["mode"] == "wallpaper":
        update(job_id, script=script, status="making_wallpapers")
        _wallpapers(job_id, script["wallpaper_prompts"])
        update(job_id, status="done")
        return
    update(job_id, script=script, status="script_review")
    if script["wallpaper_prompts"]:  # "both": wallpapers need no review, make them meanwhile
        _wallpapers(job_id, script["wallpaper_prompts"])


def _wallpapers(job_id: str, prompts: list[str]) -> None:
    update(job_id, wallpaper_status="making")
    files, errors = generate_wallpapers(job_dir(job_id), prompts)
    update(job_id, wallpaper_status="done", wallpaper_files=[f.name for f in files], wallpaper_errors=errors)


def script_action(job_id: str, action: str, feedback: str = "") -> None:
    job = load(job_id)
    if job["status"] != "script_review":
        raise ValueError(f"Script review mein nahi hai (status: {job['status']})")
    if action == "approve":
        update(job_id, status="making_scenes")
        try:
            _run_bg(job_id, _scenes, None, "")
        except Busy:
            update(job_id, status="script_review")
            raise
    elif action == "reject":
        update(job_id, status="rejected")
    elif action == "edit":
        if not feedback.strip():
            raise ValueError("Feedback likho")
        update(job_id, status="revising")
        try:
            _run_bg(job_id, _revise, feedback)
        except Busy:
            update(job_id, status="script_review")
            raise
    else:
        raise ValueError("action: approve / reject / edit")


def _revise(job_id: str, feedback: str) -> None:
    job = load(job_id)
    script = write_script(job["topic"], job["research"]["notes"], job["wallpapers"], job["mode"],
                          previous=job["script"], feedback=feedback)
    script["wallpaper_prompts"] = job["script"]["wallpaper_prompts"]  # wallpapers already made; keep them
    update(job_id, script=script, status="script_review", feedback=job.get("feedback", []) + [feedback])


def _scenes(job_id: str, only: int | None, note: str) -> None:
    errors = generate_scenes(job_dir(job_id), load(job_id)["script"], only, note)
    update(job_id, status="scene_review", scene_errors=errors)


def scenes_action(job_id: str, action: str, scene: int = 0, note: str = "") -> None:
    """scene is 1-based (as shown on the page)."""
    job = load(job_id)
    if job["status"] != "scene_review":
        raise ValueError(f"Scene review mein nahi hai (status: {job['status']})")
    n = len(job["script"]["scenes"])
    if action == "approve":
        missing = [i + 1 for i in range(n) if not (job_dir(job_id) / "scenes" / f"scene_{i + 1:02d}.png").exists()]
        if missing:
            raise ValueError(f"Scene {missing} ki image nahi bani — pehle Redo karo")
        _start_clips(job_id, None)
    elif action == "redo":
        if not 1 <= scene <= n:
            raise ValueError(f"Scene 1-{n} mein se chuno")
        update(job_id, status="making_scenes", redoing=scene)
        try:
            _run_bg(job_id, _scenes, scene - 1, note.strip())
        except Busy:
            update(job_id, status="scene_review")
            raise
    else:
        raise ValueError("action: approve / redo")


def _take_video_slot() -> None:
    """One Veo job at a time, MAX_VIDEOS_PER_DAY per (UTC) day. Caller holds _lock."""
    if any(load(j)["status"] == "making_clips" for j in _active):
        raise ValueError("Ek video pehle se ban raha hai — uske baad try karo")
    today = time.strftime("%Y-%m-%d")
    usage = json.loads(USAGE.read_text()) if USAGE.exists() else {}
    if usage.get("date") != today:
        usage = {"date": today, "videos": 0}
    if usage["videos"] >= MAX_VIDEOS_PER_DAY:
        raise ValueError(f"Aaj ki video limit ({MAX_VIDEOS_PER_DAY}) poori ho gayi — kal try karo")
    usage["videos"] += 1
    USAGE.write_text(json.dumps(usage))


def _start_clips(job_id: str, only: list[int] | None) -> None:
    with _lock:
        if only is None:  # a retry of failed clips doesn't use up another daily slot
            _take_video_slot()
    update(job_id, status="making_clips")
    try:
        _run_bg(job_id, _clips, only)
    except Busy:
        update(job_id, status="scene_review" if only is None else "clips_done")
        raise


def _clips(job_id: str, only: list[int] | None) -> None:
    errors = generate_clips(job_dir(job_id), load(job_id)["script"], only)
    update(job_id, status="clips_done", clip_errors=errors)


def clips_action(job_id: str, action: str) -> None:
    job = load(job_id)
    if job["status"] != "clips_done" or action != "retry":
        raise ValueError("Sirf bane hue job mein missing clips retry ho sakte hain")
    missing = [i for i in range(len(job["script"]["scenes"])) if not clip_path(job_dir(job_id), i).exists()]
    if not missing:
        raise ValueError("Saare clips ban chuke hain")
    _start_clips(job_id, missing)
