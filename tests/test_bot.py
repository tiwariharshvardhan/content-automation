# Run: .venv/bin/python tests/test_bot.py
import sys; sys.path.insert(0, ".")
from bot import format_script, parse_new

assert parse_new("/new aasmaan neela kyun hai wallpapers=6") == ("aasmaan neela kyun hai", 6)
assert parse_new("/new@MyBot chand ka rang") == ("chand ka rang", 4)
assert parse_new("/new  wallpaper = 2 ") == ("", 2)
assert parse_new("/new") == ("", 4)

job = {"script": {"title": "A<b>", "hook": "h", "style": "s", "characters": "",
       "scenes": [{"duration": 8, "narration": "n", "caption": "c"}] * 3, "wallpaper_prompts": ["w"] * 2}}
out = format_script(job)
assert "A&lt;b&gt;" in out and "24 sec" in out and "2 wallpapers" in out
print("ok")
