from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes
from pymongo import MongoClient
import os
from dotenv import load_dotenv

load_dotenv()

client = MongoClient(os.getenv("MONGO_URI"))
db = client["mybot"]
users = db["users"]


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    users.insert_one({"user_id": update.effective_user.id})
    await update.message.reply_text("Бот запущен и Mongo работает!")


app = ApplicationBuilder().token(os.getenv("TELEGRAM_TOKEN")).build()
app.add_handler(CommandHandler("start", start))

if __name__ == "__main__":
    app.run_polling()
