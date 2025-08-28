import os
from telegram.ext import ApplicationBuilder

telegram_app = ApplicationBuilder().token(os.getenv("TELEGRAM_TOKEN")).build()
