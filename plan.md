# Content Automation — Plan

Topic do → pipeline research kare → script/prompts bane → Telegram pe review → approve hote hi wallpapers + videos generate hon.

## Decisions so far

| Cheez | Decision |
|---|---|
| Output | Wallpapers, wallpaper slideshow videos, Shorts/Reels (9:16) |
| Video style | Pura Veo AI video: chhote clips (4–8 sec) sequence mein generate, phir jod ke 15–30 sec short |
| Review | Telegram bot (Approve / Edit / Reject buttons) |
| Language | Hindi / Hinglish (baad mein iterate) |
| Credits | Google Cloud Vertex AI |

## Flow

```
/new <topic>  (Telegram)
   │
1. Research      Gemini + Google Search grounding → facts, angles, trending hooks
   │
2. Script        Gemini → JSON: title, hook, scenes[] (har scene: visual prompt,
   │             duration, Hindi voice/dialogue line, caption), wallpaper prompts[]
   │
3. Review ◄──┐   Telegram pe script + scene list. Buttons: ✅ Approve  ✏️ Edit  ❌ Reject
   │         └── Edit = feedback text bhejo → Gemini script revise kare → wapas review
   │
4. Keyframes     Har scene ki ek reference image (Gemini image model) — characters/style
   │             har clip mein same rahe, isliye pehle images. (Optional: ye bhi review pe bhejo)
   │
5. Clips         Veo image-to-video, scene by scene, sequence mein. Fail ho to retry.
   │
6. Assemble      ffmpeg: clips jodo + transitions + Hindi captions (+ voiceover/music agar chahiye)
   │
7. Deliver       Final video + wallpapers Telegram pe bhejo (+ output/ folder / GCS)
```

Wallpapers: step 2 ke prompts se seedha Gemini image model → phone (9:16) / desktop (16:9) sizes → Telegram pe bhejo. Slideshow = wallpapers + zoom/pan + music, ffmpeg se (koi Veo cost nahi).

## Kya-kya chahiye (research)

| Kaam | Google Cloud service | Note |
|---|---|---|
| Research | Gemini (latest Flash/Pro) + Grounding with Google Search | ~5,000 grounded queries/month free, phir ~$14 / 1,000 |
| Script | Gemini | Structured JSON output |
| Images / wallpapers | Gemini image model (e.g. `gemini-3.1-flash-image`) | Imagen 3/4 Vertex pe deprecated (Jun 2026) — Gemini image use karenge |
| Video clips | Veo 3.1 (Lite / Fast / Standard) | 4–8 sec per clip, image-to-video, native audio. ~$0.05–0.60 per second (tier pe depend) |
| Voiceover (agar Veo audio kaafi na ho) | Chirp 3 HD TTS ya Gemini TTS | Hindi voices hain. Chirp 3 HD ~$30 / 1M chars |
| Storage | Cloud Storage bucket | Veo output ke liye zaroori ho sakta hai |
| Joining | ffmpeg (local) | Free |
| Bot | Telegram Bot API (python-telegram-bot) | Free |

**Auth:** Vertex AI pe Veo/image ke liye usually service account (ADC) chahiye; sirf API key se sab models chalenge ya nahi — pehle step mein test karna hai.

### Cost estimate (ek 30 sec short)

| Tier | 4 clips × 8 sec = 32 sec |
|---|---|
| Veo Lite | ~$2–3 |
| Veo Fast | ~$3–10 |
| Veo Standard | ~$13–19 |

Retries alag. Research + script + images = cents mein. **Har job pe budget cap** rakhenge (e.g. max $X, warna ruk ke poochhe).

## Tech stack

- Python 3.12, `google-genai` SDK (Vertex mode)
- `python-telegram-bot`
- ffmpeg
- State: har job ka ek folder `output/<job_id>/` with `job.json` (status, script, cost). DB abhi nahi.
- Run: shuru mein Mac pe local. Baad mein Cloud Run / VM agar 24x7 chahiye.

## Repo layout (target)

```
pipeline/
  research.py   script.py   images.py   video.py   assemble.py
bot.py          # Telegram bot: commands + review buttons
wallpaper/      video/   # prompt templates / styles
output/         # gitignored
```

## Build order (milestones)

1. **Setup check** — GCP auth, ek Gemini call, ek image, ek 4-sec Veo clip. Real cost dekho.
2. **Research + script** — topic → script JSON (CLI se).
3. **Telegram review loop** — /new, approve/edit/reject.
4. **Wallpapers** — approve ke baad wallpapers Telegram pe.
5. **Video** — keyframes → Veo clips → ffmpeg join → Telegram pe final short.
6. **Slideshow** — wallpapers → video.
7. Baad mein: auto-upload (YouTube/Instagram), scheduling, multiple topics queue.

## Open questions (tu bata)

1. **Telegram bot:** naya bot banayein ya `Lokal Bot` wala reuse? Sirf tu use karega (tere chat ID tak lock)?
2. **Budget:** per video max kitna? Kaunsa Veo tier default — Lite / Fast / Standard?
3. **Audio:** Veo ka native audio (ambient + dialogue) kaafi hai, ya alag Hindi voiceover (TTS) + background music chahiye?
4. **Keyframe review:** clips banne se pehle images bhi approve karni hain? (Paisa bachata hai, ek step badhta hai.)
5. **Wallpapers:** kitne per topic, aur phone / desktop / dono?
6. **Topics kaisa content:** facts/explainer, story, motivational, devotional…? Isse script ka format tay hoga.
7. **GCP:** service account JSON hai ya sirf API key? GCP project ID aur region?
8. **Publishing:** abhi sirf Telegram pe deliver, ya auto-upload bhi chahiye?

## Sources

- [Vertex AI pricing](https://cloud.google.com/vertex-ai/generative-ai/pricing)
- [Veo 3.1 Lite on Vertex AI](https://cloud.google.com/blog/products/ai-machine-learning/veo-3-1-lite-and-a-new-veo-upscaling-capability-on-vertex-ai)
- [Imagen 4 docs / deprecation](https://docs.cloud.google.com/vertex-ai/generative-ai/docs/models/imagen/4-0-generate), [Vertex AI release notes](https://docs.cloud.google.com/vertex-ai/generative-ai/docs/release-notes)
- [Grounding with Google Search](https://docs.cloud.google.com/vertex-ai/generative-ai/docs/grounding/ground-with-google-search)
- [Text-to-Speech pricing](https://cloud.google.com/text-to-speech/pricing)

> Prices secondary sources se hain aur aapas mein match nahi karte — milestone 1 mein real billing se verify karenge.
