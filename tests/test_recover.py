# Run: .venv/bin/python tests/test_recover.py
import sys, json, tempfile; sys.path.insert(0, ".")
from pathlib import Path
from pipeline import jobs

jobs.OUTPUT = Path(tempfile.mkdtemp())
def job(name, status):
    (jobs.OUTPUT / name).mkdir()
    (jobs.OUTPUT / name / "job.json").write_text(json.dumps({"status": status, "redoing": 3}))
job("a", "making_scenes"); job("b", "making_clips"); job("c", "improving"); job("d", "scene_review")

fixed = jobs.recover_interrupted()
get = lambda n: json.loads((jobs.OUTPUT / n / "job.json").read_text())
assert sorted(fixed) == ["a", "b", "c"]
assert get("a")["status"] == "scene_review" and "redoing" not in get("a")  # can redo the missing frame
assert get("b")["status"] == "clips_done"                                  # can retry missing clips
assert get("c")["status"] == "error" and "restarted" in get("c")["error"]
assert get("d")["status"] == "scene_review" and get("d")["redoing"] == 3   # untouched
print("ok")
