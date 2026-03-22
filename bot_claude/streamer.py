import asyncio
import logging
import time
from telegram import Bot

logger = logging.getLogger(__name__)

# Telegram limits
MAX_MSG_LEN = 4096
EDIT_INTERVAL = 2.5  # segundos entre edits (rate limit ~30/min)


class TelegramStreamer:
    """Envia respuestas de Claude Code en streaming editando mensajes de Telegram."""

    def __init__(self, chat_id: int, bot: Bot):
        self.chat_id = chat_id
        self.bot = bot
        self._message_id: int | None = None
        self._buffer = ""
        self._last_edit: float = 0
        self._sent_len = 0  # cuanto del buffer ya se envio/edito

    async def append(self, text: str):
        """Agrega texto al buffer y edita mensaje si paso el intervalo."""
        self._buffer += text

        now = time.monotonic()
        if now - self._last_edit < EDIT_INTERVAL:
            return

        await self._flush()

    async def tool_status(self, tool_name: str):
        """Envia status de herramienta en uso."""
        status = f"Usando: {tool_name}..."
        if self._message_id:
            # Agregar al buffer
            self._buffer += f"\n\n_{status}_"
            await self._flush()
        else:
            msg = await self.bot.send_message(
                chat_id=self.chat_id,
                text=f"_{status}_",
                parse_mode="Markdown",
            )
            self._message_id = msg.message_id
            self._sent_len = len(self._buffer)
            self._last_edit = time.monotonic()

    async def finalize(self) -> str:
        """Envio final con texto completo. Retorna el texto total."""
        if not self._buffer.strip():
            return ""

        await self._flush(force=True)
        return self._buffer

    async def _flush(self, force: bool = False):
        """Envia o edita mensaje con el contenido actual del buffer."""
        text = self._buffer.strip()
        if not text:
            return

        # Si el texto no cambio desde el ultimo edit, no hacer nada
        if not force and len(text) == self._sent_len:
            return

        try:
            if not self._message_id:
                # Primer envio
                display = text[-MAX_MSG_LEN:] if len(text) > MAX_MSG_LEN else text
                msg = await self.bot.send_message(
                    chat_id=self.chat_id,
                    text=display,
                )
                self._message_id = msg.message_id
            else:
                # Si el texto excede el limite, enviar nuevo mensaje
                if len(text) > MAX_MSG_LEN:
                    # Enviar lo que queda en el mensaje actual
                    # y crear uno nuevo con el texto reciente
                    overflow = text[self._sent_len:]
                    if len(overflow) > MAX_MSG_LEN:
                        overflow = overflow[-MAX_MSG_LEN:]

                    msg = await self.bot.send_message(
                        chat_id=self.chat_id,
                        text=overflow,
                    )
                    self._message_id = msg.message_id
                else:
                    await self.bot.edit_message_text(
                        chat_id=self.chat_id,
                        message_id=self._message_id,
                        text=text,
                    )

            self._sent_len = len(text)
            self._last_edit = time.monotonic()

        except Exception as e:
            # Telegram puede fallar por rate limit o mensaje no modificado
            logger.debug(f"Streamer flush error: {e}")
