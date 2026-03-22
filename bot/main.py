import logging
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, CallbackQueryHandler, filters
from bot.config import TELEGRAM_BOT_TOKEN
from telegram import BotCommand
from bot.handlers import start, help_cmd, tools, clear, show_id, think, nothink, mode, handle_message
from bot import db
from bot_claude.handlers import (
    claude_cmd, ollama_cmd, cnew_cmd, cswitch_cmd, clist_cmd,
    cmode_cmd, cdir_cmd, cstop_cmd, cinfo_cmd, permission_callback,
)
from bot_claude.manager import session_manager

logging.basicConfig(
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)


async def post_init(application):
    """Initialize DB pool and register bot commands."""
    await db.get_pool()
    logger.info("DB pool inicializado")

    # Registrar comandos en el menú de Telegram (no critico si falla)
    try:
        await application.bot.set_my_commands([
            BotCommand("start", "Iniciar bot"),
            BotCommand("help", "Mostrar comandos disponibles"),
            BotCommand("think", "Activar modo thinking"),
            BotCommand("nothink", "Modo normal (respuesta directa)"),
            BotCommand("mode", "Ver modo actual"),
            BotCommand("clear", "Limpiar historial de conversacion"),
            BotCommand("tools", "Ver herramientas MCP disponibles"),
            BotCommand("id", "Ver tu chat ID"),
            BotCommand("claude", "Activar backend Claude Code"),
            BotCommand("ollama", "Volver a backend Ollama"),
            BotCommand("cnew", "Nueva sesion Claude (nombre path)"),
            BotCommand("cswitch", "Cambiar sesion activa"),
            BotCommand("clist", "Listar sesiones Claude"),
            BotCommand("cmode", "Cambiar modo (plan/edit/auto/ask)"),
            BotCommand("cdir", "Cambiar directorio de trabajo"),
            BotCommand("cstop", "Matar sesion Claude"),
            BotCommand("cinfo", "Info sesion activa"),
        ])
        logger.info("Comandos del bot registrados")
    except Exception as e:
        logger.warning(f"No se pudieron registrar comandos (no critico): {e}")


async def post_shutdown(application):
    """Close DB pool and Claude sessions on shutdown."""
    await session_manager.destroy_all()
    await db.close_pool()
    logger.info("DB pool cerrado")


def main():
    app = (
        ApplicationBuilder()
        .token(TELEGRAM_BOT_TOKEN)
        .connect_timeout(30)
        .read_timeout(30)
        .write_timeout(30)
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
    # Claude Code handlers
    app.add_handler(CommandHandler("claude", claude_cmd))
    app.add_handler(CommandHandler("ollama", ollama_cmd))
    app.add_handler(CommandHandler("cnew", cnew_cmd))
    app.add_handler(CommandHandler("cswitch", cswitch_cmd))
    app.add_handler(CommandHandler("clist", clist_cmd))
    app.add_handler(CommandHandler("cmode", cmode_cmd))
    app.add_handler(CommandHandler("cdir", cdir_cmd))
    app.add_handler(CommandHandler("cstop", cstop_cmd))
    app.add_handler(CommandHandler("cinfo", cinfo_cmd))
    # Callback para botones de permisos Claude
    app.add_handler(CallbackQueryHandler(permission_callback, pattern=r"^cperm_"))
    # Message handler (routes to Ollama or Claude based on backend)
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    logger.info("Bot iniciado. Polling...")
    app.run_polling()


if __name__ == "__main__":
    main()
