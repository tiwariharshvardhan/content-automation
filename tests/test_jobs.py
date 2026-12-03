# Run: .venv/bin/python tests/test_jobs.py
import sys, tempfile, json; sys.path.insert(0, ".")
from pathlib import Path
from pipeline import jobs

jobs.USAGE = Path(tempfile.mkdtemp()) / "_usage.json"
for _ in range(jobs.MAX_VIDEOS_PER_DAY):
    jobs._take_video_slot()
try:
    jobs._take_video_slot()
    raise AssertionError("6th video should be blocked")
except ValueError as e:
    assert "limit" in str(e)
jobs.USAGE.write_text(json.dumps({"date": "2000-01-01", "videos": 99}))  # new day resets
jobs._take_video_slot()
assert json.loads(jobs.USAGE.read_text())["videos"] == 1
print("ok")
