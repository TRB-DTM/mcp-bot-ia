import logging
from telegram import Update
from telegram.ext import ContextTypes
from bot.config import ALLOWED_CHAT_IDS
from bot.ai_client import AIClient

logger = logging.getLogger(__name__)
ai = AIClient()


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    if ALLOWED_CHAT_IDS and chat_id not in ALLOWED_CHAT_IDS:
        logger.warning(f"Acceso no autorizado: chat_id={chat_id}")
        await update.message.reply_text("No autorizado.")
        return
    await update.message.reply_text(
        "MCP Bot listo. Escribe lo que necesites y lo ejecuto en tu maquina.\n\n"
        "Comandos:\n"
        "/clear - Limpiar historial\n"
        "/id - Ver tu chat ID"
    )


async def clear(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    if ALLOWED_CHAT_IDS and chat_id not in ALLOWED_CHAT_IDS:
        return
    await ai.clear(chat_id)
    await update.message.reply_text("Historial limpiado.")


async def show_id(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Show the user's chat ID (useful for setup)."""
    await update.message.reply_text(f"Tu chat ID: `{update.effective_chat.id}`", parse_mode="Markdown")


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    if ALLOWED_CHAT_IDS and chat_id not in ALLOWED_CHAT_IDS:
        return

    text = update.message.text
    if not text:
        return

    await update.effective_chat.send_action("typing")

    try:
        response = await ai.chat(chat_id, text)

        # Telegram max message length is 4096
        if len(response) > 4000:
            for i in range(0, len(response), 4000):
                chunk = response[i:i + 4000]
                await update.message.reply_text(chunk)
        else:
            await update.message.reply_text(response)

    except Exception as e:
        logger.error(f"Error procesando mensaje: {e}", exc_info=True)
        await update.message.reply_text(f"Error: {str(e)[:200]}")
