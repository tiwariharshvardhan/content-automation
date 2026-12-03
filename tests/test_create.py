# Run: .venv/bin/python tests/test_create.py
import sys; sys.path.insert(0, ".")
from pipeline.create import MAX_IMAGES, clean

p = clean({"title": "t", "image_prompts": ["a", "b"], "make_video": True, "motion_prompts": ["m"], "duration": 5})
assert p["motion_prompts"][0] == "m" and len(p["motion_prompts"]) == 2  # one motion prompt per image
assert p["duration"] == 8  # only 4/6/8 allowed

p = clean({"title": "t", "image_prompts": ["a"], "make_video": False, "motion_prompts": ["x"], "duration": 6})
assert p["motion_prompts"] == [] and p["duration"] == 6  # no video -> no motion prompts

p = clean({"title": "t", "image_prompts": ["x"] * 20, "make_video": False, "motion_prompts": [], "duration": 8})
assert len(p["image_prompts"]) == MAX_IMAGES  # cost guard

try:
    clean({"title": "t", "image_prompts": [" "], "make_video": False, "motion_prompts": [], "duration": 8})
    raise AssertionError("empty prompts should fail")
except ValueError:
    pass
print("ok")
