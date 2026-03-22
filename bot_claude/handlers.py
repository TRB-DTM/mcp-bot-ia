import asyncio
import json
import logging
import re
from pathlib import Path

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes

from bot.config import ALLOWED_CHAT_IDS
from bot_claude.config import CLAUDE_BIN, MODE_MAP
from bot_claude.manager import session_manager
from bot_claude.streamer import TelegramStreamer

logger = logging.getLogger(__name__)

# --- Backend switching ---

_backend: dict[int, str] = {}


def get_backend(chat_id: int) -> str:
    return _backend.get(chat_id, "ollama")


def set_backend(chat_id: int, backend: str):
    _backend[chat_id] = backend


def _authorized(chat_id: int) -> bool:
    return not ALLOWED_CHAT_IDS or chat_id in ALLOWED_CHAT_IDS


# --- Comandos ---

async def claude_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Activar backend Claude Code."""
    chat_id = update.effective_chat.id
    if not _authorized(chat_id):
        return

    if not CLAUDE_BIN:
        await update.message.reply_text("Claude Code CLI no encontrado en el sistema.")
        return

    set_backend(chat_id, "claude")
    session = session_manager.get_or_create(chat_id)

    await update.message.reply_text(
        f"Backend: *Claude Code*\n"
        f"Sesion: `{session.name}`\n"
        f"Modo: `{session.permission_mode}`\n"
        f"Dir: `{session.cwd}`\n\n"
        f"Comandos: /cnew /cswitch /clist /cmode /cdir /cstop /cinfo /ollama",
        parse_mode="Markdown",
    )


async def ollama_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Volver a backend Ollama."""
    chat_id = update.effective_chat.id
    if not _authorized(chat_id):
        return

    set_backend(chat_id, "ollama")
    await update.message.reply_text("Backend: *Ollama*", parse_mode="Markdown")


async def cnew_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/cnew [nombre] [path] - Nueva sesion Claude."""
    chat_id = update.effective_chat.id
    if not _authorized(chat_id):
        return

    args = context.args or []
    name = args[0] if len(args) >= 1 else None
    cwd = args[1] if len(args) >= 2 else None

    if cwd and not Path(cwd).expanduser().is_dir():
        await update.message.reply_text(f"Directorio no existe: {cwd}")
        return

    try:
        session = session_manager.new_session(chat_id, name=name, cwd=cwd)
        set_backend(chat_id, "claude")
        await update.message.reply_text(
            f"Nueva sesion: `{session.name}`\n"
            f"Modo: `{session.permission_mode}`\n"
            f"Dir: `{session.cwd}`",
            parse_mode="Markdown",
        )
    except ValueError as e:
        await update.message.reply_text(str(e))


async def cswitch_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/cswitch <nombre> - Cambiar sesion activa."""
    chat_id = update.effective_chat.id
    if not _authorized(chat_id):
        return

    args = context.args or []
    if not args:
        await update.message.reply_text("Uso: /cswitch <nombre>")
        return

    try:
        session = session_manager.switch(chat_id, args[0])
        await update.message.reply_text(
            f"Sesion activa: `{session.name}`\n"
            f"Modo: `{session.permission_mode}`\n"
            f"Dir: `{session.cwd}`\n"
            f"Session ID: `{session.session_id or 'nueva'}`",
            parse_mode="Markdown",
        )
    except ValueError as e:
        await update.message.reply_text(str(e))


async def clist_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/clist - Listar sesiones."""
    chat_id = update.effective_chat.id
    if not _authorized(chat_id):
        return

    sessions = session_manager.list_sessions(chat_id)
    if not sessions:
        await update.message.reply_text("No hay sesiones Claude activas. Usa /claude o /cnew.")
        return

    lines = ["*Sesiones Claude Code:*\n"]
    for s in sessions:
        marker = " (activa)" if s["active"] else ""
        sid = s["session_id"][:12] + "..." if s["session_id"] else "nueva"
        lines.append(
            f"{'>' if s['active'] else ' '} `{s['name']}`{marker}\n"
            f"   Modo: {s['mode']} | Dir: {s['cwd']}\n"
            f"   ID: {sid}"
        )

    await update.message.reply_text("\n".join(lines), parse_mode="Markdown")


async def cmode_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/cmode <plan|edit|auto|ask> - Cambiar modo."""
    chat_id = update.effective_chat.id
    if not _authorized(chat_id):
        return

    args = context.args or []
    if not args or args[0] not in MODE_MAP:
        modes = "\n".join(
            f"  `{k}` - {v}" for k, v in {
                "plan": "Solo lectura, planifica",
                "edit": "Acepta ediciones auto",
                "auto": "Full auto, no pregunta",
                "ask": "Pregunta antes de actuar",
            }.items()
        )
        await update.message.reply_text(f"Uso: /cmode <modo>\n\n{modes}", parse_mode="Markdown")
        return

    session = session_manager.get_active(chat_id)
    if not session:
        await update.message.reply_text("No hay sesion activa. Usa /claude primero.")
        return

    session.set_mode(args[0])
    await update.message.reply_text(
        f"Modo cambiado a `{args[0]}` ({MODE_MAP[args[0]]})\n"
        f"Nota: aplica desde el proximo mensaje.",
        parse_mode="Markdown",
    )


async def cdir_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/cdir <path> - Cambiar directorio de trabajo."""
    chat_id = update.effective_chat.id
    if not _authorized(chat_id):
        return

    args = context.args or []
    if not args:
        await update.message.reply_text("Uso: /cdir <path>")
        return

    path = args[0]
    expanded = Path(path).expanduser()
    if not expanded.is_dir():
        await update.message.reply_text(f"Directorio no existe: {path}")
        return

    session = session_manager.get_active(chat_id)
    if not session:
        await update.message.reply_text("No hay sesion activa. Usa /claude primero.")
        return

    session.set_cwd(str(expanded))
    await update.message.reply_text(f"Directorio: `{expanded}`", parse_mode="Markdown")


async def cstop_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/cstop [nombre] - Matar sesion."""
    chat_id = update.effective_chat.id
    if not _authorized(chat_id):
        return

    args = context.args or []
    name = args[0] if args else None

    await session_manager.destroy(chat_id, name)
    await update.message.reply_text(
        f"Sesion {'`' + name + '`' if name else 'activa'} destruida.",
        parse_mode="Markdown",
    )


async def cinfo_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/cinfo - Info de sesion activa."""
    chat_id = update.effective_chat.id
    if not _authorized(chat_id):
        return

    session = session_manager.get_active(chat_id)
    if not session:
        await update.message.reply_text("No hay sesion activa. Usa /claude primero.")
        return

    info = session.info()
    await update.message.reply_text(
        f"*Sesion:* `{info['name']}`\n"
        f"*Modo:* `{info['mode']}`\n"
        f"*Dir:* `{info['cwd']}`\n"
        f"*Session ID:* `{info['session_id'] or 'nueva (sin mensajes aun)'}`\n"
        f"*Proceso:* {'activo' if info['alive'] else 'inactivo'}",
        parse_mode="Markdown",
    )


# --- Pending permission retries ---
# chat_id -> {"prompt": str, "denials": list}
_pending_retries: dict[int, dict] = {}


# --- Handler de mensajes ---

async def _keep_typing(chat):
    """Mantiene indicador 'escribiendo...' activo."""
    try:
        while True:
            await chat.send_action("typing")
            await asyncio.sleep(4)
    except asyncio.CancelledError:
        pass


def _format_denials(denials: list) -> str:
    """Formatea permission_denials para mostrar en Telegram."""
    lines = []
    for d in denials:
        tool = d.get("tool_name", "?")
        inp = d.get("tool_input", {})
        # Mostrar info relevante segun la herramienta
        if tool == "Bash":
            detail = inp.get("command", str(inp))[:120]
        elif tool in ("Write", "Edit"):
            detail = inp.get("file_path", str(inp))[:120]
        else:
            detail = str(inp)[:120]
        lines.append(f"  - `{tool}`: {detail}")
    return "\n".join(lines)


async def _run_claude_stream(session, text: str, streamer: TelegramStreamer,
                             chat, force_bypass: bool = False) -> tuple[str, list]:
    """Ejecuta Claude Code y procesa el stream. Retorna (texto_final, permission_denials)."""
    typing_task = asyncio.create_task(_keep_typing(chat))
    denials = []

    try:
        async for event in session.send_message(text, force_bypass=force_bypass):
            etype = event.get("type", "")

            if etype == "assistant":
                message = event.get("message", {})
                for block in message.get("content", []):
                    if block.get("type") == "text":
                        await streamer.append(block["text"])
                    elif block.get("type") == "tool_use":
                        await streamer.tool_status(block.get("name", "herramienta"))

            elif etype == "result":
                result_text = event.get("result", "")
                if result_text and not streamer._buffer:
                    await streamer.append(result_text)

                if event.get("is_error"):
                    error_msg = event.get("error", "Error desconocido")
                    await streamer.append(f"\n\nError: {error_msg}")

                # Capturar permission_denials
                denials = event.get("permission_denials", [])

            elif etype == "error":
                await streamer.append(event.get("message", "Error desconocido"))

        final_text = await streamer.finalize()
        typing_task.cancel()
        return final_text, denials

    except Exception as e:
        typing_task.cancel()
        raise


async def claude_handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Procesa mensaje de texto cuando el backend es Claude Code."""
    chat_id = update.effective_chat.id
    text = update.message.text
    if not text:
        return

    session = session_manager.get_or_create(chat_id)
    streamer = TelegramStreamer(chat_id, context.bot)

    try:
        final_text, denials = await _run_claude_stream(
            session, text, streamer, update.effective_chat
        )

        # Extraer y enviar imagenes [IMAGE:/path]
        if final_text:
            image_pattern = re.compile(r'\[IMAGE:(.*?)\]')
            images = image_pattern.findall(final_text)
            for img_path in images:
                img_path = img_path.strip()
                path = Path(img_path)
                if path.exists() and path.is_file():
                    with open(path, "rb") as photo:
                        await update.message.reply_photo(photo=photo)

        if not final_text.strip() and not denials:
            await update.message.reply_text("(Claude Code no genero respuesta)")

        # Si hay permisos denegados, preguntar al usuario
        if denials:
            _pending_retries[chat_id] = {"prompt": text, "denials": denials}
            denial_text = _format_denials(denials)

            keyboard = InlineKeyboardMarkup([
                [
                    InlineKeyboardButton("Aprobar", callback_data="cperm_approve"),
                    InlineKeyboardButton("Denegar", callback_data="cperm_deny"),
                ],
            ])

            await context.bot.send_message(
                chat_id=chat_id,
                text=f"Claude Code necesita permisos para:\n{denial_text}\n\nAprobar?",
                reply_markup=keyboard,
                parse_mode="Markdown",
            )

    except Exception as e:
        logger.error(f"Error en claude_handle_message: {e}", exc_info=True)
        await update.message.reply_text(f"Error: {str(e)[:200]}")


async def permission_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Maneja los botones de aprobacion/denegacion de permisos."""
    query = update.callback_query
    await query.answer()

    chat_id = query.message.chat_id
    data = query.data

    if data == "cperm_approve":
        pending = _pending_retries.pop(chat_id, None)
        if not pending:
            await query.edit_message_text("(Sin accion pendiente)")
            return

        await query.edit_message_text("Aprobado. Reintentando con permisos...")

        session = session_manager.get_active(chat_id)
        if not session:
            await context.bot.send_message(chat_id=chat_id, text="No hay sesion activa.")
            return

        streamer = TelegramStreamer(chat_id, context.bot)
        try:
            final_text, _ = await _run_claude_stream(
                session, pending["prompt"], streamer,
                query.message.chat, force_bypass=True
            )

            if final_text:
                image_pattern = re.compile(r'\[IMAGE:(.*?)\]')
                images = image_pattern.findall(final_text)
                for img_path in images:
                    img_path = img_path.strip()
                    path = Path(img_path)
                    if path.exists() and path.is_file():
                        with open(path, "rb") as photo:
                            await context.bot.send_photo(chat_id=chat_id, photo=photo)

            if not final_text.strip():
                await context.bot.send_message(chat_id=chat_id, text="(Sin respuesta)")

        except Exception as e:
            logger.error(f"Error en retry con permisos: {e}", exc_info=True)
            await context.bot.send_message(chat_id=chat_id, text=f"Error: {str(e)[:200]}")

    elif data == "cperm_deny":
        _pending_retries.pop(chat_id, None)
        await query.edit_message_text("Permisos denegados.")
