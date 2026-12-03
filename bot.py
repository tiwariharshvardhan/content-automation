"""Telegram bot: /new <topic> [wallpapers=N] -> script review (Approve / Edit / Reject).

Run: .venv/bin/python bot.py
"""
import asyncio
import html
import logging
import os
import re
from pathlib import Path

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import Application, CallbackQueryHandler, CommandHandler, ContextTypes, MessageHandler, filters

from pipeline.script import load_job, new_job, save_job, write_script

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)  # its URLs contain the bot token

OUTPUT = Path("output")
ALLOWED = os.environ.get("TELEGRAM_ALLOWED_CHAT_ID", "").strip()


def parse_new(text: str) -> tuple[str, int]:
    """'/new topic words wallpapers=6' -> ('topic words', 6). Default 4 wallpapers."""
    topic = re.sub(r"^/new(@\w+)?\s*", "", text.strip())
    n = 4
    m = re.search(r"\s*\bwallpapers?\s*=\s*(\d+)\s*$", topic)
    if m:
        n, topic = int(m.group(1)), topic[: m.start()]
    return topic.strip(), n


def format_script(job: dict) -> str:
    s = job["script"]
    total = sum(sc["duration"] for sc in s["scenes"])
    lines = [
        f"<b>{html.escape(s['title'], quote=False)}</b>  ({total} sec, {len(s['scenes'])} scenes)",
        f"<i>Hook:</i> {html.escape(s['hook'], quote=False)}",
        f"<i>Style:</i> {html.escape(s['style'], quote=False)}",
    ]
    if s["characters"]:
        lines.append(f"<i>Character:</i> {html.escape(s['characters'], quote=False)}")
    for i, sc in enumerate(s["scenes"], 1):
        lines.append(f"\n<b>#{i} · {sc['duration']}s</b>\n🗣 {html.escape(sc['narration'], quote=False)}\n💬 {html.escape(sc['caption'], quote=False)}")
    lines.append(f"\n🖼 {len(s['wallpaper_prompts'])} wallpapers")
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
        await update.message.reply_text("Ready. Bhej: /new <topic> wallpapers=6")


async def new(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not allowed(update):
        return
    topic, n = parse_new(update.message.text)
    if not topic:
        await update.message.reply_text("Topic do: /new <topic> wallpapers=6")
        return
    await update.message.reply_text(f"🔎 Research + script: {topic} ({n} wallpapers)… 1-2 min")
    try:
        job_dir = await asyncio.to_thread(new_job, topic, n)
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
        await q.message.reply_text("✅ Approved. (Images/video next milestones mein judenge.)")
    elif action == "reject":
        job["status"] = "rejected"
        save_job(job_dir, job)
        await q.message.reply_text("❌ Rejected.")
    elif action == "edit":
        context.chat_data["editing"] = job_id
        await q.message.reply_text("✏️ Kya badalna hai? Feedback likh ke bhej.")


async def on_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not allowed(update):
        return
    job_id = context.chat_data.pop("editing", None)
    if not job_id:
        await update.message.reply_text("Naya topic? /new <topic> wallpapers=6")
        return
    job_dir = OUTPUT / job_id
    job = load_job(job_dir)
    await update.message.reply_text("✏️ Script revise ho rahi hai…")
    try:
        job["script"] = await asyncio.to_thread(
            write_script, job["topic"], job["research"]["notes"], job["wallpapers"], job["script"], update.message.text)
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
    app = Application.builder().token(token).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("new", new))
    app.add_handler(CallbackQueryHandler(on_button))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_text))
    app.run_polling()


if __name__ == "__main__":
    main()
