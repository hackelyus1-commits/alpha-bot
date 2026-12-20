import os
import logging
import threading
from pathlib import Path
from http.server import HTTPServer, BaseHTTPRequestHandler
from dotenv import load_dotenv
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, ContextTypes, filters
from openai import OpenAI

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")
AI_API_KEY = os.getenv("AI_API_KEY")
AI_BASE_URL = os.getenv("AI_BASE_URL", "https://api.groq.com/openai/v1")
AI_MODEL = os.getenv("AI_MODEL", "llama-3.1-70b-versatile")

client = OpenAI(api_key=AI_API_KEY, base_url=AI_BASE_URL)

logging.basicConfig(level=logging.INFO)
log = logging.getLogger(__name__)

ALPHA_PATH = Path(__file__).parent / "alpha_system.txt"
SYSTEM_PROMPT = ALPHA_PATH.read_text(encoding="utf-8")

chat_history = {}


class HealthHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
        self.end_headers()
        self.wfile.write(b"ALPHA SYSTEM running")

    def log_message(self, *args):
        pass


def run_health():
    port = int(os.environ.get("PORT", 10000))
    log.info(f"Health server on port {port}")
    HTTPServer(("0.0.0.0", port), HealthHandler).serve_forever()


async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_history[update.effective_chat.id] = []
    await update.message.reply_text("🦅 ALPHA SYSTEM جاهز. أرسل أي طلب.")


async def cmd_reset(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_history[update.effective_chat.id] = []
    await update.message.reply_text("✅ تم مسح المحادثة.")


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    text = update.message.text
    if not text:
        return

    history = chat_history.setdefault(chat_id, [])
    history.append({"role": "user", "content": text})
    if len(history) > 40:
        history[:] = history[-40:]

    messages = [{"role": "system", "content": SYSTEM_PROMPT}] + history

    try:
        await context.bot.send_chat_action(chat_id=chat_id, action="typing")
        resp = client.chat.completions.create(
            model=AI_MODEL,
            messages=messages,
            temperature=0.7,
            max_tokens=2500
        )
        answer = resp.choices[0].message.content
    except Exception as e:
        answer = f"⚠️ خطأ: {e}"

    history.append({"role": "assistant", "content": answer})
    await update.message.reply_text(answer[:4096])


def main():
    threading.Thread(target=run_health, daemon=True).start()
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("reset", cmd_reset))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    log.info("ALPHA-CROW BOT running...")
    app.run_polling()


if __name__ == "__main__":
    main()
