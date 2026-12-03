"""Website + API. Run locally: .venv/bin/uvicorn app:app --reload --port 8080"""
import io
import time
import zipfile
from pathlib import Path

from fastapi import FastAPI, HTTPException, UploadFile
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from pipeline import jobs
from pipeline.transcribe import transcribe

app = FastAPI()
jobs.recover_interrupted()  # jobs cut off by a restart become reviewable/retryable again
MAX_AUDIO = 10 * 1024 * 1024


class NewJob(BaseModel):
    text: str
    mode: str  # "wallpaper" (Photo) or "video"


class ScriptAction(BaseModel):
    action: str
    feedback: str = ""


class SceneAction(BaseModel):
    action: str
    scene: int = 0
    note: str = ""


def _file(d: Path, name: str) -> Path:
    # Only our own generated names: wallpaper_NN.png / scene_NN.png / clip_NN.mp4
    folder = {"wallpaper": "wallpapers", "scene": "scenes", "clip": "clips"}.get(name.split("_")[0])
    f = d / folder / name if folder else None
    if not f or "/" in name or ".." in name or not f.is_file():
        raise HTTPException(404, "File not found")
    return f


def _dir(job_id: str) -> Path:
    try:
        return jobs.job_dir(job_id)
    except KeyError:
        raise HTTPException(404, "Job not found")


@app.post("/api/transcribe")
async def api_transcribe(audio: UploadFile):
    data = await audio.read(MAX_AUDIO + 1)
    if not data or len(data) > MAX_AUDIO:
        raise HTTPException(400, "Audio is empty or too large")
    try:
        return {"text": transcribe(data)}
    except Exception as e:
        raise HTTPException(500, f"Transcription failed: {e}"[:300])


@app.post("/api/jobs")
def api_create(body: NewJob):
    text = body.text.strip()[:500]
    try:
        return {"id": jobs.create(text, body.mode)}
    except jobs.Busy:
        raise HTTPException(429, "Server is busy, try again in a few minutes")
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.get("/api/jobs/{job_id}")
def api_get(job_id: str):
    d = _dir(job_id)
    job = jobs.load(job_id)
    job.pop("research", None)  # big + internal
    job["now"] = time.time()  # server clock, so the page's progress estimate isn't thrown off by clock skew
    if job.get("mode") == "wallpaper" and "script" in job:
        job["script"] = {"title": job["script"]["title"]}  # wallpaper prompts stay hidden
    elif "script" in job:
        job["script"] = {k: v for k, v in job["script"].items() if k != "wallpaper_prompts"}
    job["files"] = sorted(p.name for p in (d / "wallpapers").glob("*.png"))
    # ?v=mtime so a redone scene image isn't served from browser cache
    job["scene_files"] = {p.name: int(p.stat().st_mtime) for p in sorted((d / "scenes").glob("*.png"))}
    job["clip_files"] = {p.name: int(p.stat().st_mtime) for p in sorted((d / "clips").glob("*.mp4"))}
    return job


@app.post("/api/jobs/{job_id}/script")
def api_script(job_id: str, body: ScriptAction):
    _dir(job_id)
    try:
        jobs.script_action(job_id, body.action, body.feedback[:1000])
    except jobs.Busy:
        raise HTTPException(429, "Server is busy, try again in a few minutes")
    except ValueError as e:
        raise HTTPException(400, str(e))
    return {"ok": True}


@app.post("/api/jobs/{job_id}/scenes")
def api_scenes(job_id: str, body: SceneAction):
    _dir(job_id)
    try:
        jobs.scenes_action(job_id, body.action, body.scene, body.note[:500])
    except jobs.Busy:
        raise HTTPException(429, "Server is busy, try again in a few minutes")
    except ValueError as e:
        raise HTTPException(400, str(e))
    return {"ok": True}


@app.post("/api/jobs/{job_id}/clips")
def api_clips(job_id: str, body: SceneAction):
    _dir(job_id)
    try:
        jobs.clips_action(job_id, body.action)
    except jobs.Busy:
        raise HTTPException(429, "Server is busy, try again in a few minutes")
    except ValueError as e:
        raise HTTPException(400, str(e))
    return {"ok": True}


@app.get("/api/jobs/{job_id}/files/{name}")
def api_file(job_id: str, name: str, download: bool = False):
    return FileResponse(_file(_dir(job_id), name), filename=name if download else None)


@app.get("/api/jobs/{job_id}/zip")
def api_zip(job_id: str):
    files = sorted((_dir(job_id) / "wallpapers").glob("*.png"))
    if not files:
        raise HTTPException(404, "No files yet")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_STORED) as z:  # PNGs are already compressed
        for f in files:
            z.write(f, f.name)
    buf.seek(0)
    return StreamingResponse(buf, media_type="application/zip",
                             headers={"Content-Disposition": f'attachment; filename="{job_id}.zip"'})


app.mount("/", StaticFiles(directory="web", html=True), name="web")
