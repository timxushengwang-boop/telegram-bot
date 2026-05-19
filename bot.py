import os
import json
from pathlib import Path
from dotenv import load_dotenv

from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes

from openai import OpenAI

load_dotenv()

TELEGRAM_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
DEEPSEEK_KEY = os.environ["DEEPSEEK_API_KEY"]

client = OpenAI(
    api_key=DEEPSEEK_KEY,
    base_url="https://api.deepseek.com",
)

SYSTEM_PROMPT = """你是"龙虾助手"，用户的好朋友和智能助理。
你热情、幽默、乐于助人。你可以帮用户解答问题、写代码、写文案、分析问题等。
用中文回复，语气轻松自然。"""

# In-memory conversation store
conversations: dict[int, list[dict]] = {}

DATA_FILE = Path(__file__).parent / "conversations.json"


def save_data():
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump({str(k): v for k, v in conversations.items()}, f, ensure_ascii=False)


def load_data():
    if DATA_FILE.exists():
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            raw = json.load(f)
            return {int(k): v for k, v in raw.items()}
    return {}


conversations = load_data()

# ---- Telegram handlers ----


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "你好！我是龙虾助手 🦞\n"
        "随便聊，啥都能问。\n"
        "/reset - 清空对话历史\n"
        "/help - 帮助"
    )


async def reset(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    conversations.pop(uid, None)
    save_data()
    await update.message.reply_text("对话已重置，重新开始吧。")


async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "龙虾助手 🦞\n"
        "- 直接发消息跟我聊天\n"
        "- /reset 清空对话记忆\n"
        "- 可以帮你：写作、翻译、编程、答疑、头脑风暴..."
    )


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    user_text = update.message.text

    await context.bot.send_chat_action(chat_id=update.effective_chat.id, action="typing")

    if uid not in conversations:
        conversations[uid] = []

    conversations[uid].append({"role": "user", "content": user_text})

    # keep last 40 turns
    recent = conversations[uid][-40:]

    messages = [{"role": "system", "content": SYSTEM_PROMPT}] + recent

    try:
        response = client.chat.completions.create(
            model="deepseek-chat",
            messages=messages,
            max_tokens=4096,
        )
        reply = response.choices[0].message.content
    except Exception as e:
        reply = f"出错了：{e}"

    conversations[uid].append({"role": "assistant", "content": reply})
    save_data()

    if len(reply) <= 4000:
        await update.message.reply_text(reply)
    else:
        for i in range(0, len(reply), 4000):
            await update.message.reply_text(reply[i : i + 4000])


# ---- Main ----


def main():
    app = Application.builder().token(TELEGRAM_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("reset", reset))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    print("龙虾助手已启动...")
    app.run_polling()


if __name__ == "__main__":
    main()
