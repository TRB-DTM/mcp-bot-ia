import asyncio
import logging
import re
from pathlib import Path
import httpx
from telegram import Update
from telegram.ext import ContextTypes
from bot.config import ALLOWED_CHAT_IDS, OLLAMA_URL
from bot.ai_client import AIClient
from bot_claude.handlers import get_backend, claude_handle_message

logger = logging.getLogger(__name__)
ai = AIClient()


def _authorized(chat_id: int) -> bool:
    return not ALLOWED_CHAT_IDS or chat_id in ALLOWED_CHAT_IDS


HELP_TEXT = (
    "Comandos disponibles:\n\n"
    "/start - Iniciar bot\n"
    "/help - Mostrar esta ayuda\n"
    "/tools - Ver herramientas MCP disponibles\n"
    "/think - Activar modo thinking (razona antes de responder)\n"
    "/nothink - Modo normal (respuesta directa)\n"
    "/mode - Ver modo actual\n"
    "/clear - Limpiar historial de conversacion\n"
    "/id - Ver tu chat ID"
)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    if not _authorized(chat_id):
        logger.warning(f"Acceso no autorizado: chat_id={chat_id}")
        await update.message.reply_text("No autorizado.")
        return

    thinking = ai.get_thinking(chat_id)
    current = "thinking" if thinking else "normal"

    await update.message.reply_text(
        f"MCP Bot listo. Escribe lo que necesites y lo ejecuto en tu maquina.\n\n"
        f"Modo actual: *{current}*\n\n"
        f"{HELP_TEXT}",
        parse_mode="Markdown",
    )


async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    if not _authorized(chat_id):
        return
    await update.message.reply_text(HELP_TEXT)


async def think(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    if not _authorized(chat_id):
        return
    ai.set_thinking(chat_id, True)
    await update.message.reply_text("Modo *thinking* activado. La IA razonara antes de responder.", parse_mode="Markdown")


async def nothink(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    if not _authorized(chat_id):
        return
    ai.set_thinking(chat_id, False)
    await update.message.reply_text("Modo *normal* activado. Respuesta directa sin razonamiento.", parse_mode="Markdown")


async def mode(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    if not _authorized(chat_id):
        return
    thinking = ai.get_thinking(chat_id)
    current = "thinking" if thinking else "normal"
    await update.message.reply_text(
        f"Modo actual: *{current}*\n\n"
        "Usa /think o /nothink para cambiar.",
        parse_mode="Markdown",
    )


async def clear(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    if not _authorized(chat_id):
        return
    await ai.clear(chat_id)
    await update.message.reply_text("Historial limpiado.")


async def show_id(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(f"Tu chat ID: `{update.effective_chat.id}`", parse_mode="Markdown")


async def tools(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    if not _authorized(chat_id):
        return

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(f"{OLLAMA_URL}/api/version")
            ollama_status = "running" if resp.status_code == 200 else "error"
    except Exception as e:
        await update.message.reply_text(f"No se pudo conectar a Ollama: {e}")
        return

    from bot.ai_client import OLLAMA_TOOLS
    total = len(OLLAMA_TOOLS)

    lines = [
        f"*MCP Tools* ({total} herramientas)\n",
        f"Ollama: {ollama_status} (directo, sin bridge)\n",
    ]
    for t in OLLAMA_TOOLS:
        fn = t["function"]
        lines.append(f"• `{fn['name']}` - {fn['description'][:60]}")

    await update.message.reply_text("\n".join(lines), parse_mode="Markdown")


async def _keep_typing(chat):
    """Mantiene el indicador 'escribiendo...' activo cada 4 segundos."""
    try:
        while True:
            await chat.send_action("typing")
            await asyncio.sleep(4)
    except asyncio.CancelledError:
        pass


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    if not _authorized(chat_id):
        return

    text = update.message.text
    if not text:
        return

    # Backend switching: Claude Code o Ollama
    if get_backend(chat_id) == "claude":
        await claude_handle_message(update, context)
        return

    typing_task = asyncio.create_task(_keep_typing(update.effective_chat))

    try:
        response = await ai.chat(chat_id, text)

        typing_task.cancel()

        # Extract image paths [IMAGE:/path/to/file.png]
        image_pattern = re.compile(r'\[IMAGE:(.*?)\]')
        images = image_pattern.findall(response)
        clean_response = image_pattern.sub('', response).strip()

        # Send text response if there is one
        if clean_response:
            if len(clean_response) > 4000:
                for i in range(0, len(clean_response), 4000):
                    chunk = clean_response[i:i + 4000]
                    await update.message.reply_text(chunk)
            else:
                await update.message.reply_text(clean_response)

        # Send images as photos
        for img_path in images:
            img_path = img_path.strip()
            path = Path(img_path)
            if path.exists() and path.is_file():
                with open(path, "rb") as photo:
                    await update.message.reply_photo(photo=photo)
            else:
                await update.message.reply_text(f"No se encontro la imagen: {img_path}")

    except Exception as e:
        typing_task.cancel()
        logger.error(f"Error procesando mensaje: {e}", exc_info=True)
        await update.message.reply_text(f"Error: {str(e)[:200]}")
