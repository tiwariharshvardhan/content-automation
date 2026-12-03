# Run: .venv/bin/python tests/test_script.py
import sys; sys.path.insert(0, ".")
from pipeline.script import validate

ok = {"scenes": [{"duration": 8}] * 3, "wallpaper_prompts": ["a"] * 6}
assert validate(ok, 6) == []
assert validate({**ok, "scenes": [{"duration": 8}] * 5}, 6)  # 40s too long
assert validate({**ok, "scenes": [{"duration": 4}] * 3}, 6)  # 12s too short
assert validate({**ok, "scenes": [{"duration": 5}] * 4}, 6)  # clips are 4/6/8 sec only
assert validate(ok, 4)  # wrong wallpaper count
assert validate({"wallpaper_prompts": ["a"] * 3}, 3) == []  # wallpaper-only has no scenes
assert validate({"wallpaper_prompts": ["a"] * 2}, 3)
print("ok")
