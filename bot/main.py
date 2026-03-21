import logging
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, filters
from bot.config import TELEGRAM_BOT_TOKEN
from telegram import BotCommand
from bot.handlers import start, help_cmd, tools, clear, show_id, think, nothink, mode, handle_message
from bot import db

logging.basicConfig(
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)


async def post_init(application):
    """Initialize DB pool and register bot commands."""
    await db.get_pool()
    logger.info("DB pool inicializado")

    # Registrar comandos en el menú de Telegram (reemplaza cualquier lista anterior)
    await application.bot.set_my_commands([
        BotCommand("start", "Iniciar bot"),
        BotCommand("help", "Mostrar comandos disponibles"),
        BotCommand("think", "Activar modo thinking"),
        BotCommand("nothink", "Modo normal (respuesta directa)"),
        BotCommand("mode", "Ver modo actual"),
        BotCommand("clear", "Limpiar historial de conversacion"),
        BotCommand("tools", "Ver herramientas MCP disponibles"),
        BotCommand("id", "Ver tu chat ID"),
    ])
    logger.info("Comandos del bot registrados")


async def post_shutdown(application):
    """Close DB pool on shutdown."""
    await db.close_pool()
    logger.info("DB pool cerrado")


def main():
    app = (
        ApplicationBuilder()
        .token(TELEGRAM_BOT_TOKEN)
        .post_init(post_init)
        .post_shutdown(post_shutdown)
        .build()
    )

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(CommandHandler("tools", tools))
    app.add_handler(CommandHandler("think", think))
    app.add_handler(CommandHandler("nothink", nothink))
    app.add_handler(CommandHandler("mode", mode))
    app.add_handler(CommandHandler("clear", clear))
    app.add_handler(CommandHandler("id", show_id))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    logger.info("Bot iniciado. Polling...")
    app.run_polling()


if __name__ == "__main__":
    main()
