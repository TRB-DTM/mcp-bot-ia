import asyncio
import json
import logging
from typing import AsyncIterator

from bot_claude.config import CLAUDE_BIN, CLAUDE_MAX_TURNS, CLAUDE_TIMEOUT, MODE_MAP

logger = logging.getLogger(__name__)


class ClaudeCodeSession:
    """Representa UNA conversacion con Claude Code CLI."""

    def __init__(self, name: str, cwd: str, permission_mode: str = "plan"):
        self.name = name
        self.cwd = cwd
        self.permission_mode = permission_mode
        self.session_id: str | None = None
        self._process: asyncio.subprocess.Process | None = None
        self._lock = asyncio.Lock()

    def set_mode(self, mode: str):
        if mode not in MODE_MAP:
            raise ValueError(f"Modo invalido: {mode}. Usa: {', '.join(MODE_MAP)}")
        self.permission_mode = mode

    def set_cwd(self, path: str):
        self.cwd = path

    def info(self) -> dict:
        return {
            "name": self.name,
            "session_id": self.session_id,
            "mode": self.permission_mode,
            "cwd": self.cwd,
            "alive": self._process is not None and self._process.returncode is None,
        }

    async def stop(self):
        if self._process and self._process.returncode is None:
            try:
                self._process.terminate()
                await asyncio.wait_for(self._process.wait(), timeout=5)
            except (asyncio.TimeoutError, ProcessLookupError):
                try:
                    self._process.kill()
                except ProcessLookupError:
                    pass
            self._process = None

    def _build_cmd(self, text: str, force_bypass: bool = False) -> list[str]:
        if not CLAUDE_BIN:
            raise RuntimeError("Claude Code CLI no encontrado")

        if force_bypass:
            cli_mode = "bypassPermissions"
        else:
            cli_mode = MODE_MAP.get(self.permission_mode, "bypassPermissions")

        cmd = [
            CLAUDE_BIN,
            "-p", text,
            "--output-format", "stream-json",
            "--verbose",
            "--permission-mode", cli_mode,
            "--max-turns", str(CLAUDE_MAX_TURNS),
        ]

        if self.session_id:
            cmd.extend(["--resume", self.session_id])

        return cmd

    async def send_message(self, text: str, force_bypass: bool = False) -> AsyncIterator[dict]:
        """Envia mensaje a Claude Code, yield eventos stream-json."""
        async with self._lock:
            cmd = self._build_cmd(text, force_bypass=force_bypass)

            logger.info(
                f"[{self.name}] Ejecutando Claude Code: mode={self.permission_mode} "
                f"cwd={self.cwd} prompt={text[:80]}..."
            )

            self._process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=self.cwd,
            )

            # Leer stderr en background para evitar bloqueo de buffer
            stderr_task = asyncio.create_task(self._drain_stderr())

            try:
                async with asyncio.timeout(CLAUDE_TIMEOUT):
                    async for event in self._read_events():
                        # Capturar session_id del evento init
                        if event.get("type") == "system" and event.get("subtype") == "init":
                            sid = event.get("session_id")
                            if sid:
                                self.session_id = sid
                                logger.info(f"[{self.name}] Session ID: {sid}")

                        yield event

                        # Si es resultado final, terminamos
                        if event.get("type") == "result":
                            break

            except asyncio.TimeoutError:
                logger.error(f"[{self.name}] Timeout ({CLAUDE_TIMEOUT}s)")
                yield {
                    "type": "error",
                    "message": f"Timeout: Claude Code tardo mas de {CLAUDE_TIMEOUT // 60} minutos",
                }
            except Exception as e:
                logger.error(f"[{self.name}] Error: {e}", exc_info=True)
                yield {"type": "error", "message": f"Error: {e}"}
            finally:
                await self.stop()
                stderr_task.cancel()
                try:
                    await stderr_task
                except asyncio.CancelledError:
                    pass

    async def _read_events(self) -> AsyncIterator[dict]:
        """Lee stdout linea por linea, parsea JSON events."""
        assert self._process and self._process.stdout

        while True:
            line = await self._process.stdout.readline()
            if not line:
                # Proceso termino
                break

            line_str = line.decode("utf-8", errors="replace").strip()
            if not line_str:
                continue

            try:
                event = json.loads(line_str)
                yield event
            except json.JSONDecodeError:
                logger.debug(f"[{self.name}] Non-JSON: {line_str[:200]}")

    async def _drain_stderr(self):
        """Lee stderr para evitar bloqueo de buffer."""
        assert self._process and self._process.stderr
        try:
            while True:
                line = await self._process.stderr.readline()
                if not line:
                    break
                msg = line.decode("utf-8", errors="replace").strip()
                if msg:
                    logger.debug(f"[{self.name}] stderr: {msg[:300]}")
        except asyncio.CancelledError:
            pass
