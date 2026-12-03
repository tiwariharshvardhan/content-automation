# content-automation

Automated content pipeline: give a topic → research → script → human review → generate.

## Flow
1. **Topic** — you provide a topic + what you want (wallpapers / videos).
2. **Research** — pipeline researches the topic (Vertex AI / Gemini).
3. **Script** — drafts scripts / prompts from the research.
4. **Review** — you approve or edit the script.
5. **Generate** — on approval, generates the content.

## Modules
- Images: Nano Banana 2.1 (`gemini-nano-banana-2.1`)
- Video: Omni 1.2 Flash (`gemini-omni-1.2-flash`, Interactions API)
- Text / prompt writing: `gemini-3-flash-preview`

Model IDs live in `pipeline/gcp.py`.

## Setup
Copy `.env.example` to `.env` and fill in your Google Cloud details. Never commit `.env`.
