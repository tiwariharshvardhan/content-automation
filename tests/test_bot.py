# Run: .venv/bin/python tests/test_bot.py
import sys; sys.path.insert(0, ".")
from bot import format_script

job = {"script": {"title": "A<b>", "hook": "h", "style": "s", "characters": "",
       "scenes": [{"duration": 8, "narration": "n", "caption": "c"}] * 3, "wallpaper_prompts": ["w"] * 2}}
out = format_script(job)
assert "A&lt;b&gt;" in out and "24 sec" in out and "2 wallpapers" in out

job["script"]["wallpaper_prompts"] = []  # video-only
assert "wallpapers" not in format_script(job)

wall = {"script": {"title": "T", "style": "s", "wallpaper_prompts": ["p1", "p2", "p3"]}}
out = format_script(wall)
assert "sirf wallpapers" in out and "#3: p3" in out
print("ok")
