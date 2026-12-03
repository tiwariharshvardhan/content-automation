"""Read what the user wants from a free-text command.

"chand pe daag kyun, 3 wallpaper bana"  -> wallpaper only, 3
"chand pe daag kyun, clip bana"         -> video only
"chand pe daag kyun"                    -> both, 2 wallpapers
"""
import re

DEFAULT_WALLPAPERS = 2
MAX_WALLPAPERS = 10  # cost guard

NUM_WORDS = {"ek": 1, "one": 1, "do": 2, "two": 2, "teen": 3, "three": 3, "char": 4, "chaar": 4, "four": 4,
             "paanch": 5, "panch": 5, "five": 5, "chhe": 6, "che": 6, "six": 6, "saat": 7, "seven": 7,
             "aath": 8, "eight": 8, "nau": 9, "nine": 9, "das": 10, "ten": 10}
WALL = r"(?:wall\s*papers?|वॉलपेपर)"  # not bare "wall": topics like "great wall"
COUNT_OF = r"(?:wall\s*papers?|photos?|pics?|images?|वॉलपेपर|फोटो|तस्वीर)"  # "3 photo", "teen wallpaper"
VIDEO = r"\b(?:clips?|videos?|shorts?|reels?)\b|क्लिप|वीडियो"


def parse_request(text: str) -> tuple[str, str, int]:
    """Returns (topic, mode, n_wallpapers). mode: 'wallpaper' | 'video' | 'both'."""
    topic = re.sub(r"^/new(@\w+)?\s*", "", text.strip()).strip()
    low = topic.lower()
    wants_wall = re.search(WALL, low) is not None
    wants_video = re.search(VIDEO, low) is not None
    mode = "wallpaper" if wants_wall and not wants_video else "video" if wants_video and not wants_wall else "both"

    n = DEFAULT_WALLPAPERS
    nums = "|".join(NUM_WORDS)
    m = (re.search(rf"(\d+)\s*{COUNT_OF}", low)                  # "3 wallpaper" / "3 photo"
         or re.search(rf"{COUNT_OF}\s*[=:]?\s*(\d+)", low)       # "wallpapers=6"
         or re.search(rf"\b({nums})\s*{COUNT_OF}", low))         # "teen photo"
    if m:
        g = m.group(1)
        n = int(g) if g.isdigit() else NUM_WORDS[g]
    n = max(1, min(n, MAX_WALLPAPERS))
    if mode == "video":
        n = 0
    return topic, mode, n
