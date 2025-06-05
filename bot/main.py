from fastapi import FastAPI

from bot.bot import *

# FastAPI-приложение
app = FastAPI()
reset_database()


# Запуск Telegram-бота при старте FastAPI
@app.on_event("startup")
async def start_bot():
    if os.getenv("RUN_MAIN") != "true":
        return
    global telegram_app
    telegram_app = ApplicationBuilder().token(os.getenv("TELEGRAM_TOKEN")).build()

    conv_handler = ConversationHandler(
        entry_points=[CommandHandler("register", register)],
        states={
            NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, name_received)],
            AGE: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, age_received),
                CommandHandler("skip", skip_age)
            ],
            OCCUPATION: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, occupation_received),
                CommandHandler("skip", skip_occupation)
            ],
            TAGS: [CallbackQueryHandler(handle_tag_selection)],
            GOAL: [MessageHandler(filters.TEXT & ~filters.COMMAND, goal_received)],
            BIO: [MessageHandler(filters.TEXT & ~filters.COMMAND, bio_received)],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
        per_user=True,
    )

    telegram_app.add_handler(CommandHandler("start", start))
    telegram_app.add_handler(conv_handler)
    telegram_app.add_handler(CommandHandler("profile", profile))
    telegram_app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text_buttons))


    # запуск в фоне
    await telegram_app.initialize()
    await telegram_app.start()
    await telegram_app.updater.start_polling()


@app.on_event("shutdown")
async def shutdown_bot():
    global telegram_app
    await telegram_app.updater.stop()
    await telegram_app.stop()
    await telegram_app.shutdown()
