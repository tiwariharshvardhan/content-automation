from google.genai import types

from .gcp import TEXT_MODEL, client

PROMPT = """Topic: {topic}

Research this topic for a 15-30 second Hindi/Hinglish YouTube Short in the
"aisa kyun hota hai" (why does this happen) facts/story style.
Use Google Search. Give:
1. The core scientific/real explanation in simple words.
2. 3-5 surprising, accurate facts.
3. 2-3 strong hook ideas (first line that stops the scroll).
4. A visual idea that would make it look great as a short.
Only include facts you found support for."""


def research(topic: str) -> dict:
    r = client().models.generate_content(
        model=TEXT_MODEL,
        contents=PROMPT.format(topic=topic),
        config=types.GenerateContentConfig(tools=[types.Tool(google_search=types.GoogleSearch())]),
    )
    meta = r.candidates[0].grounding_metadata
    sources = [
        {"title": c.web.title, "url": c.web.uri}
        for c in (meta.grounding_chunks or [] if meta else [])
        if c.web
    ]
    return {"notes": r.text, "sources": sources}
