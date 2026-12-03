"""Telegram bot: /new <topic + what you want> -> review (Approve / Edit / Reject) -> generate.

Run: .venv/bin/python bot.py
"""
import asyncio
import html
import logging
import os
from pathlib import Path

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, InputMediaDocument, Update
from telegram.ext import Application, CallbackQueryHandler, CommandHandler, ContextTypes, MessageHandler, filters

from pipeline.chunker import TELEGRAM_ALBUM_MAX, chunk
from pipeline.images import generate_wallpapers
from pipeline.request import parse_request
from pipeline.script import load_job, new_job, save_job, write_script

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)  # its URLs contain the bot token

OUTPUT = Path("output")
HELP = ("Bhej: /new <topic> + kya chahiye\n"
        "• /new chand pe daag kyun → video + 2 wallpapers\n"
        "• /new chand pe daag kyun, 3 wallpaper bana → sirf 3 wallpapers\n"
        "• /new chand pe daag kyun, clip bana → sirf video")
ALLOWED = os.environ.get("TELEGRAM_ALLOWED_CHAT_ID", "").strip()


def format_script(job: dict) -> str:
    s = job["script"]
    e = lambda t: html.escape(t, quote=False)  # noqa: E731
    if "scenes" not in s:  # wallpaper-only
        lines = [f"<b>{e(s['title'])}</b>  (sirf wallpapers)", f"<i>Style:</i> {e(s['style'])}"]
        lines += [f"\n🖼 #{i}: {e(p)}" for i, p in enumerate(s["wallpaper_prompts"], 1)]
        return "\n".join(lines)[:4000]
    total = sum(sc["duration"] for sc in s["scenes"])
    lines = [
        f"<b>{e(s['title'])}</b>  ({total} sec, {len(s['scenes'])} scenes)",
        f"<i>Hook:</i> {e(s['hook'])}",
        f"<i>Style:</i> {e(s['style'])}",
    ]
    if s["characters"]:
        lines.append(f"<i>Character:</i> {html.escape(s['characters'], quote=False)}")
    for i, sc in enumerate(s["scenes"], 1):
        lines.append(f"\n<b>#{i} · {sc['duration']}s</b>\n🗣 {html.escape(sc['narration'], quote=False)}\n💬 {html.escape(sc['caption'], quote=False)}")
    if s["wallpaper_prompts"]:
        lines.append(f"\n🖼 + {len(s['wallpaper_prompts'])} wallpapers")
    return "\n".join(lines)[:4000]  # Telegram limit is 4096


def buttons(job_id: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([[
        InlineKeyboardButton("✅ Approve", callback_data=f"approve:{job_id}"),
        InlineKeyboardButton("✏️ Edit", callback_data=f"edit:{job_id}"),
        InlineKeyboardButton("❌ Reject", callback_data=f"reject:{job_id}"),
    ]])


def allowed(update: Update) -> bool:
    return bool(ALLOWED) and str(update.effective_chat.id) == ALLOWED


async def send_script(update: Update, job_dir: Path) -> None:
    await update.effective_chat.send_message(
        format_script(load_job(job_dir)), parse_mode="HTML", reply_markup=buttons(job_dir.name))


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not ALLOWED:
        await update.message.reply_text(f"Tera chat ID: {update.effective_chat.id}\n.env mein TELEGRAM_ALLOWED_CHAT_ID set karke bot restart kar.")
    elif allowed(update):
        await update.message.reply_text(HELP)


async def new(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not allowed(update):
        return
    topic, mode, n = parse_request(update.message.text)
    if not topic:
        await update.message.reply_text(HELP)
        return
    what = {"wallpaper": f"sirf {n} wallpapers", "video": "sirf video", "both": f"video + {n} wallpapers"}[mode]
    await update.message.reply_text(f"🔎 Research: {topic}\n→ {what}… 1-2 min")
    try:
        job_dir = await asyncio.to_thread(new_job, topic, n, mode)
    except Exception as e:
        logging.exception("new_job failed")
        await update.message.reply_text(f"❌ Fail: {e}"[:1000])
        return
    await send_script(update, job_dir)


async def on_button(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    if not allowed(update):
        await q.answer()
        return
    action, job_id = q.data.split(":", 1)
    job_dir = OUTPUT / job_id
    if not (job_dir / "job.json").exists():  # callback data comes from Telegram; don't trust it as a path
        await q.answer("Job nahi mila")
        return
    job = load_job(job_dir)
    if job["status"] != "script_review":
        await q.answer(f"Already {job['status']}")
        return
    await q.answer()
    await q.edit_message_reply_markup(None)  # stop double clicks
    if action == "approve":
        job["status"] = "approved"
        save_job(job_dir, job)
        await q.message.reply_text("✅ Approved.")
        if job["script"]["wallpaper_prompts"]:
            await make_wallpapers(update, job_dir)
        if job.get("mode", "both") != "wallpaper":
            await q.message.reply_text("🎬 Video (scene images + Veo clips) abhi bana nahi — agle milestones mein judega.")
    elif action == "reject":
        job["status"] = "rejected"
        save_job(job_dir, job)
        await q.message.reply_text("❌ Rejected.")
    elif action == "edit":
        context.chat_data["editing"] = job_id
        await q.message.reply_text("✏️ Kya badalna hai? Feedback likh ke bhej.")


async def make_wallpapers(update: Update, job_dir: Path) -> None:
    job = load_job(job_dir)
    prompts = job["script"]["wallpaper_prompts"]
    chat = update.effective_chat
    await chat.send_message(f"🖼 {len(prompts)} wallpapers ban rahe hain (2K, 9:16)…")
    try:
        files, errors = await asyncio.to_thread(generate_wallpapers, job_dir, prompts)
        job["wallpaper_files"] = [f.name for f in files]
        job["status"] = "wallpapers_done"
        save_job(job_dir, job)
        # Sent as documents so Telegram doesn't compress them
        for album in chunk(files, TELEGRAM_ALBUM_MAX):
            if len(album) == 1:  # Telegram albums need 2-10 items
                await chat.send_document(album[0].read_bytes(), filename=album[0].name, read_timeout=120, write_timeout=120)
            else:
                await chat.send_media_group([InputMediaDocument(f.read_bytes(), filename=f.name) for f in album],
                                            read_timeout=120, write_timeout=120)
    except Exception as e:
        logging.exception("wallpapers failed")
        await chat.send_message(f"❌ Wallpapers fail: {e}"[:1000] + f"\nFiles (agar bane): {job_dir}/wallpapers")
        return
    msg = f"✅ {len(files)}/{len(prompts)} wallpapers ready."
    if errors:
        msg += "\n⚠️ Fail:\n" + "\n".join(errors)
    await chat.send_message(msg[:4000])


async def on_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not allowed(update):
        return
    job_id = context.chat_data.pop("editing", None)
    if not job_id:
        await update.message.reply_text(HELP)
        return
    job_dir = OUTPUT / job_id
    job = load_job(job_dir)
    await update.message.reply_text("✏️ Script revise ho rahi hai…")
    try:
        job["script"] = await asyncio.to_thread(
            write_script, job["topic"], job["research"]["notes"], job["wallpapers"],
            mode=job.get("mode", "both"), previous=job["script"], feedback=update.message.text)
    except Exception as e:
        logging.exception("revise failed")
        context.chat_data["editing"] = job_id  # let them retry
        await update.message.reply_text(f"❌ Fail: {e}"[:1000] + "\nFeedback dobara bhej.")
        return
    job.setdefault("feedback", []).append(update.message.text)
    save_job(job_dir, job)
    await send_script(update, job_dir)


def main() -> None:
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    if not token:
        raise SystemExit("TELEGRAM_BOT_TOKEN missing in .env")
    # concurrent: a long generation must not block other messages/buttons
    app = Application.builder().token(token).concurrent_updates(True).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("new", new))
    app.add_handler(CallbackQueryHandler(on_button))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_text))
    app.run_polling()


if __name__ == "__main__":
    main()
