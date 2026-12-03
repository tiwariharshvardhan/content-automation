# Content Automation — Plan (v2: Website on GCP)

User website pe aata hai → bol ke ya likh ke batata hai kya chahiye → wallpapers seedha ban ke wahin dikhte hain (download) → video ke liye script review → scene images review → saare clips ban ke ek final short + alag clips download.

Telegram bot hata diya. Sab kuch browser + GCP pe, ek public live link ke saath (demo ke liye; demo ke baad band).

## Decisions

| Cheez | Decision |
|---|---|
| Interface | Website (ek page). Text box + 🎤 mic button |
| Hosting | GCP Cloud Run — free `*.run.app` live link |
| Access | Public link, sirf demo ke liye. Demo ke baad service band/delete |
| Wallpapers | Seedha ban jaayein, koi review nahi, prompts user ko nahi dikhte. Default 2, user jitne bole utne (max 10) |
| Video | 2 review: (1) script — chunks/scenes dikhao, Approve / Edit / Reject (2) scene images — Approve / Redo scene N |
| Video style | Veo 3.1 **Standard**, 4–8 sec clips, Veo ka apna Hindi audio, 9:16 |
| Content | Facts / story "aisa kyun hota hai", Hindi / Hinglish |
| Chunking | Script ko 4–8 sec scenes mein todna (max 32 sec). Clip generation quota ke hisaab se batches mein |

## Photo / Video choice

Page pe dropdown: **🖼 Photo (wallpaper)** ya **🎬 Video** — mode sirf dropdown se aata hai, text se andaza nahi.
- Photo: text se count padha jaata hai ("3 photo", "teen wallpaper", "photos=4"), na likho to **2**, max 10. Seedha ban ke dikhte hain, koi review nahi.
- Video: script review → scene images review → Veo clips. Text mein photo count likha ho to bhi ignore.

## User flow (browser)

```
[ 🎤 / text: "chand pe daag kyun hote hain, 3 wallpaper bana" ]  [Bhejo]
        │
   Gemini samjhe: topic + mode (wallpaper / video / both) + count
        │
 ┌──────┴───────────────────────────┐
 │ Wallpaper                         │ Video
 │ research → prompts (hidden)       │ research → script (scenes/chunks)
 │ → images ban ke grid mein dikhein │ → 📝 Script card: scenes, narration, duration
 │ → ⬇ har ek / ⬇ sab (zip)          │    [Approve] [Edit: feedback box] [Reject]
 └───────────────────────────────────┘ → scene images grid
                                         [Approve] [🔁 Redo scene N]
                                       → Veo clips (progress: 2/4 ban gaye…)
                                       → final short player + ⬇ video + ⬇ har clip
```

Page har ~5 sec job status poll karta hai, to progress live dikhega.

## Architecture (simple rakha hai)

```
Browser (static HTML + JS, ek page)
   │  fetch /api/...
Cloud Run service (FastAPI, Python) — ek hi container: website + API + background kaam
   │
   ├─ Vertex AI: Gemini (research, script, intent, voice→text), Gemini image, Veo 3.1
   ├─ Cloud Storage bucket: jobs/<id>/job.json, wallpapers/, scenes/, clips/, final.mp4
   └─ ffmpeg (container ke andar): clips jodna + Hindi captions
```

- **State:** `output/<job_id>/job.json` + files. Cloud Run pe bucket ko `output/` par **volume mount** karenge — code wahi local files wala, alag storage code nahi. DB nahi.
- **Lambe kaam** (wallpapers ~min, Veo clips ~min): API turant job_id lautaati hai, kaam background thread mein, browser poll karta hai.
  - Cloud Run: `--no-cpu-throttling --min-instances=1 --max-instances=1` taaki background kaam beech mein na ruke.
  - *shortcut:* instance restart pe chalta hua kaam ruk jaata hai (jo files ban chuki, bucket mein safe). Demo ke liye theek; real use ke liye Cloud Run Jobs / Cloud Tasks.
- **Voice:** browser mic record (MediaRecorder) → `/api/transcribe` → Gemini Hindi/Hinglish text → text box mein aa jaata hai, user dekh ke bhejta hai.
- **Intent:** voice ko Gemini Roman Hinglish + digits mein likhta hai ("teen" → "3"), phir wahi `pipeline/request.py` parser mode/count nikalta hai. Alag Gemini intent call nahi.
- **Downloads:** files API se stream (`/api/jobs/<id>/files/<name>`), "sab download" = zip.

### API

| Endpoint | Kaam |
|---|---|
| `POST /api/transcribe` | audio → text |
| `POST /api/jobs` | `{text}` → job_id (intent + research + script/wallpapers start) |
| `GET /api/jobs/<id>` | status, script, file list, progress |
| `POST /api/jobs/<id>/script` | `approve` / `reject` / `edit {feedback}` |
| `POST /api/jobs/<id>/scenes` | `approve` / `redo {scene}` |
| `GET /api/jobs/<id>/files/<name>` | download (image / clip / final / zip) |

## Public link ke liye safety (login nahi, isliye)

- Server-side hard caps: max 10 wallpapers per request, **max 5 video jobs per din** (poore site pe), ek time pe 1 video job.
- GCP budget alert (e.g. $50) — email aaye agar kharcha badhe.
- Demo ke baad: `gcloud run services delete content-automation` → link band.

## Kya pehle se bana hai (reuse)

| Hissa | File | Status |
|---|---|---|
| Vertex client, models | `pipeline/gcp.py` | ✅ |
| Research (Google Search) | `pipeline/research.py` | ✅ |
| Script / wallpaper prompts | `pipeline/script.py` | ✅ (storage local → bucket karna) |
| Wallpapers (2K, chunked, 429 retry) | `pipeline/images.py`, `pipeline/chunker.py` | ✅ |
| Mode / count parser | `pipeline/request.py` | ✅ (Gemini intent ke saath fallback) |
| Website + API | `app.py`, `web/index.html`, `pipeline/jobs.py`, `pipeline/transcribe.py` | ✅ local |

## Build order

1. ✅ **Cleanup** — Telegram bot hata diya.
2. ✅ **API + background jobs** (`app.py`, `pipeline/jobs.py`).
3. ✅ **Website** (`web/index.html`) — text + mic, wallpaper grid + download + zip, script review (Approve / Edit / Reject). Local pe browser mein test kiya.
   Local chalao: `.venv/bin/uvicorn app:app --port 8080` → http://localhost:8080
4. ✅ **Deploy** — live: **https://content-automation-149983535476.us-central1.run.app**
   Redeploy: `./deploy.sh`. Bucket `gs://lokal-bot-content` (private) `output/` pe mounted. Budget alert ₹4000 (50/90/100% pe email).
   Band karna: `gcloud run services delete content-automation --region us-central1`
5. ✅ **Video: script review** card (Approve / Edit / Reject).
6. ✅ **Scene images + review** — script approve → har clip ki 1K keyframe. Scene 1 pehle banti hai, baaki uske reference se (same character/style). Approve, ya kisi scene ka Redo (optional note ke saath). Live pe test kiya.
7. ✅ **Veo clips** — scenes approve → Veo 3.1 Standard image-to-video (scene image se shuru), Hindi narration prompt mein, 2 clips parallel, 429 pe backoff. Clips ek-ek karke page pe aate hain (player + download). Fail hue clips ka "dobara banao" button.
   Limits: ek time pe 1 video, poori site pe 5 videos/din (`output/_usage.json`). Ek 6-sec clip ~1 min mein bana; Hindi line poori, koi on-screen text nahi.
8. **Assemble** — ffmpeg join + Hindi captions → final.mp4, player + downloads.
9. Baad mein: wallpaper slideshow, login, auto-upload.

## Tujhe karna padega (ek baar)

1. gcloud CLI install: `brew install --cask google-cloud-sdk`
2. `gcloud auth login` — apne Google account se (project `lokal-bot` ka owner). Ye browser login tu khud karega.
3. Billing on hai ye confirm (Vertex chal raha hai, to shayad hai).

Uske baad APIs enable (Cloud Run, Cloud Build, Artifact Registry, Storage), bucket, deploy — main kar dunga.

## Cost

| Cheez | Approx |
|---|---|
| Veo Standard, 30 sec short | ~$13–19 (+ retries) |
| Wallpaper (2K) | cents |
| Research + script | cents |
| Cloud Run, 1 instance hamesha on (demo period) | ~$1–2 / din |
| Storage | negligible |

## Findings ab tak (milestones 1–4)

| Check | Result |
|---|---|
| Text | `gemini-3-flash-preview` (location `global`) |
| Image | `gemini-3.1-flash-image` — 2K = 1536×2752 (9:16), 4K bhi chalta hai |
| Veo | `veo-3.1-generate-001` (`us-central1`), bytes seedha response mein — Veo ke liye bucket zaroori nahi |
| Hindi audio | Veo Hindi line saaf bolta hai |
| Style | Style na do to Veo cartoon banata hai — script mein style field hai |
| Quota | Image model 4 parallel pe 429 deta hai; backoff se sab bante hain, 4 wallpapers ~4 min. Veo quota abhi test nahi |
| Narration | Live 4-clip test: 8 sec mein 23–24 words bhi poore bole gaye — chhota karne ki zaroorat nahi |
| On-screen text | Scene images mein text (clock, labels, SUBSCRIBE) aata tha aur Veo use animate karta tha. Script + image prompt mein sakht "no text" rule ke baad test mein 4/4 images clean |

## Sources

- [Vertex AI pricing](https://cloud.google.com/vertex-ai/generative-ai/pricing)
- [Veo 3.1 Lite on Vertex AI](https://cloud.google.com/blog/products/ai-machine-learning/veo-3-1-lite-and-a-new-veo-upscaling-capability-on-vertex-ai)
- [Imagen 4 docs / deprecation](https://docs.cloud.google.com/vertex-ai/generative-ai/docs/models/imagen/4-0-generate), [Vertex AI release notes](https://docs.cloud.google.com/vertex-ai/generative-ai/docs/release-notes)
- [Grounding with Google Search](https://docs.cloud.google.com/vertex-ai/generative-ai/docs/grounding/ground-with-google-search)
