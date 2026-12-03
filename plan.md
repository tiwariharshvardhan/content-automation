# Content Automation — Plan

Topic do → pipeline research kare → script bane → Telegram pe review → scene images approve → Veo clips → final short + wallpapers Telegram pe.

## Decisions

| Cheez | Decision |
|---|---|
| Output | Wallpapers, wallpaper slideshow videos, Shorts/Reels (9:16) |
| Content type | Facts / story explainers — "aisa kyun hota hai", "waisa kyun hota hai" |
| Language | Hindi / Hinglish |
| Video style | Pura Veo AI video: 4–8 sec clips sequence mein, jod ke 15–30 sec short |
| Veo tier | **Standard** (default) |
| Audio | Veo ka apna native audio (ambient + dialogue). Alag TTS/music abhi nahi |
| Review | Naya, alag Telegram bot. 2 review steps: script, phir scene images |
| Wallpaper count | Command mein bataoge (e.g. 6). Task chunker batches mein todega |
| Delivery | Sirf Telegram pe bhejna. Auto-upload abhi nahi |
| Auth | Service account JSON + GCP project ID + region (`.env` mein) |
| Run | Mac pe local |

## Flow

```
/new <topic> [wallpapers=6]        (Telegram)
   │
1. Research      Gemini + Google Search grounding → facts, "kyun hota hai" angles, hook
   │
2. Script        Gemini → JSON: title, hook, scenes[] (visual prompt, duration 4/6/8s,
   │             Hindi dialogue/narration line jo Veo bolega, caption), wallpaper prompts[]
   │
3. Review #1 ◄─┐ Telegram: script + scenes. ✅ Approve  ✏️ Edit  ❌ Reject
   │           └─ Edit = feedback bhejo → Gemini revise → wapas review
   │
4. Keyframes     Har scene ki ek image (Gemini image model), same style/characters
   │
5. Review #2 ◄─┐ Telegram: scene images album. ✅ Approve  🔁 Redo scene N  ❌ Reject
   │           └─ Redo = sirf woh scene ki image dobara
   │
6. Clips         Task chunker → Veo Standard image-to-video, scene by scene, sequence mein.
   │             Har clip ka audio Veo khud banayega. Fail → retry (max 2).
   │
7. Assemble      ffmpeg: clips jodo + Hindi captions burn-in
   │
8. Deliver       Final short + wallpapers Telegram pe
```

Wallpapers (step 2 ke prompts se) approve ke baad parallel ban sakte hain — Veo se independent. Slideshow = wallpapers + zoom/pan, ffmpeg se.

## Task chunker

Ek chhota function jo koi bhi request model ki limit ke hisaab se batches mein tod de:

```
chunk(total=6, per_call=4)  →  [4, 2]
chunk(total=10, per_call=4) →  [4, 4, 2]
```

Limits ek jagah config mein (model → max per call), taaki model badle to sirf number badle:

| Model | Per call limit (verify in milestone 1) |
|---|---|
| Gemini image | images per request |
| Veo 3.1 Standard | 1–4 videos per request, 4/6/8 sec per clip |

Video ke liye: har scene = ek Veo task, scenes order mein chalenge (sequence zaroori hai), aur ek scene ke multiple takes chahiye to wahi chunker unhe batch karega.

## Kya-kya chahiye

| Kaam | Service | Note |
|---|---|---|
| Research | Gemini + Grounding with Google Search | ~5,000 grounded queries/month free |
| Script | Gemini | Structured JSON output |
| Images / wallpapers | Gemini image model (e.g. `gemini-3.1-flash-image`) | Imagen 3/4 deprecated (Jun 2026) |
| Video + audio | Veo 3.1 Standard | Image-to-video, native audio. ~$0.40–0.60 / sec |
| Storage | Cloud Storage bucket (agar Veo output ke liye zaroori) | Milestone 1 mein check |
| Joining | ffmpeg | Local, free |
| Bot | Telegram Bot API (`python-telegram-bot`) | Naya bot @BotFather se |

### Cost (Veo Standard)

30 sec short = 4 clips × 8 sec = 32 sec → **~$13–19 per short**, retries alag. Isliye scene images review (step 5) zaroori hai — galat clip ka paisa bachta hai.
Research + script + images = cents mein.

## Milestone 1 results (2026-12-03) ✅

| Check | Result |
|---|---|
| Auth | Service account (`lokal-bot`) kaam kar raha hai |
| Text + Google Search | `gemini-3-flash-preview` (location `global`). `gemini-3-flash` GA abhi nahi |
| Image | `gemini-3.1-flash-image` — 9:16 default **768×1376** (wallpaper ke liye kam, higher size option check karna) |
| Veo | `veo-3.1-generate-001` (location `us-central1`) — 4 sec, **720×1280**, audio track ke saath |
| Veo output | Bytes seedha response mein aaye — **GCS bucket ki zaroorat nahi** |
| Hindi audio | Veo ne "आसमान नीला क्यों होता है?" saaf bola (Gemini se transcribe karke verify) |
| Style | Prompt mein style na do to Veo 3D cartoon bana deta hai — script mein style field chahiye |

Abhi verify nahi: per-call limits (multiple images/videos ek call mein), 1080p, real cost (billing report se dekhna).

## Milestone 2 results (2026-12-03) ✅

`.venv/bin/python -m pipeline.script "<topic>" --wallpapers 6` → `output/<job_id>/job.json` (research notes + sources + script).
Test topic par: 5 sources, 4 scenes (28 sec), Devanagari narration, same character har scene mein, 6 wallpaper prompts.
Dhyan: narration 20–23 words per 8 sec aa rahi hai — Veo clip mein fit hogi ya nahi, milestone 6 mein dekhna.

## Milestone 4 results (2026-12-03) ✅

Approve → wallpapers (2K = 1536×2752, 9:16) → Telegram pe documents album (uncompressed).
Chunker: 4 parallel at a time, Telegram album max 10.
Dhyan: image model 4 parallel calls pe **429 RESOURCE_EXHAUSTED** deta hai (shared quota). Backoff retry (15s→30s→60s→120s) se sab ban jaate hain, par 4 wallpapers ~4 min lete hain. 4K bhi chalta hai (3072×5504, ~16 MB).

## Request modes (2026-12-03)

`/new` free text padhta hai (`pipeline/request.py`):
- Sirf topic → video + **2 wallpapers** (default)
- "3 wallpaper bana" / "teen wallpaper" / "wallpapers=3" → **sirf wallpapers**, utne hi (max 10)
- "clip / video / short / reel bana" → **sirf video**, koi wallpaper nahi
- Dono bole ("video aur 4 wallpaper") → video + 4 wallpapers

## Tech stack

- Python 3.12, `google-genai` SDK (Vertex mode, service account)
- `python-telegram-bot`
- ffmpeg
- State: `output/<job_id>/job.json` (status, script, images, cost). DB nahi.

## Repo layout (target)

```
pipeline/
  research.py  script.py  images.py  video.py  assemble.py  chunker.py
bot.py          # Telegram: /new, review buttons, delivery
output/         # gitignored
credentials/    # gitignored — service account JSON yahan
```

## Build order

1. **Setup check** — service account auth, ek Gemini call, ek image, ek 4-sec Veo Standard clip with Hindi audio. Real cost aur per-call limits note karo.
2. **Research + script** — topic → script JSON (CLI se).
3. **Telegram bot** — naya bot, /new, script review loop.
4. **Wallpapers** — count from command, chunker, Telegram pe album.
5. **Scene images + review #2.**
6. **Veo clips + ffmpeg join** → Telegram pe final short.
7. **Slideshow** from wallpapers.

## Abhi bhi open

1. **Budget cap per video?** Standard pe ek short ~$13–19. Default cap suggest: $25 per job — isse upar jaane se pehle bot poochhe.
2. **Veo audio ke baare mein:** Veo 3.1 clip ke saath khud audio banata hai — background sound aur prompt mein likhi line bolta bhi hai. Plan yahi hai ki narration line har scene ke prompt mein Hindi mein jaaye aur Veo bole. Hindi speech quality milestone 1 mein test karenge; achhi na lagi to TTS voiceover option khula hai.
3. Bot sirf tere Telegram chat ID tak locked rahega (default yahi rakh raha hoon).

## Sources

- [Vertex AI pricing](https://cloud.google.com/vertex-ai/generative-ai/pricing)
- [Veo 3.1 Lite on Vertex AI](https://cloud.google.com/blog/products/ai-machine-learning/veo-3-1-lite-and-a-new-veo-upscaling-capability-on-vertex-ai)
- [Imagen 4 docs / deprecation](https://docs.cloud.google.com/vertex-ai/generative-ai/docs/models/imagen/4-0-generate), [Vertex AI release notes](https://docs.cloud.google.com/vertex-ai/generative-ai/docs/release-notes)
- [Grounding with Google Search](https://docs.cloud.google.com/vertex-ai/generative-ai/docs/grounding/ground-with-google-search)

> Prices secondary sources se hain — milestone 1 mein real billing se verify karenge.
