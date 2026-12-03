# content-automation

Automated content pipeline: give a topic → research → script → human review → generate.

## Flow
1. **Topic** — you provide a topic + what you want (wallpapers / videos).
2. **Research** — pipeline researches the topic (Vertex AI / Gemini).
3. **Script** — drafts scripts / prompts from the research.
4. **Review** — you approve or edit the script.
5. **Generate** — on approval, generates the content.

## Modules
- `wallpaper/` — wallpaper generation (Vertex AI Imagen)
- `video/` — video generation (Vertex AI Veo)

## Setup
Copy `.env.example` to `.env` and fill in your Google Cloud details. Never commit `.env`.
