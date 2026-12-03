# Run: .venv/bin/python tests/test_request.py
import sys; sys.path.insert(0, ".")
from pipeline.request import parse_request as p

assert p("/new chand pe daag kyun hain")[1:] == ("both", 2)
assert p("/new chand pe daag kyun, 3 wallpaper bana")[1:] == ("wallpaper", 3)
assert p("/new chand pe daag kyun wallpapers=6")[1:] == ("wallpaper", 6)
assert p("/new chand pe daag, teen wallpaper chahiye")[1:] == ("wallpaper", 3)
assert p("/new chand pe daag, wallpaper bana do")[1:] == ("wallpaper", 2)   # "bana do" is not a count
assert p("/new chand pe daag, 1 wallpaper")[1:] == ("wallpaper", 1)
assert p("/new chand pe daag, clip bana")[1:] == ("video", 0)
assert p("/new chand pe daag, short video bana")[1:] == ("video", 0)
assert p("/new chand pe daag, video aur 4 wallpaper")[1:] == ("both", 4)
assert p("/new chand pe daag, 50 wallpapers")[1:] == ("wallpaper", 10)      # capped
assert p("/new@MyBot chand")[0] == "chand"
assert p("/new")[0] == ""
assert p("/new great wall of china kyun bani")[1:] == ("both", 2)
assert p("/new chand pe daag, 3 photo bana")[2] == 3
assert p("/new chand pe daag, teen photos")[2] == 3
assert p("/new chand pe daag")[2] == 2
print("ok")
