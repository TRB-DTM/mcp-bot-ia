import logging
from bot_claude.config import CLAUDE_DEFAULT_MODE, CLAUDE_DEFAULT_CWD
from bot_claude.session import ClaudeCodeSession

logger = logging.getLogger(__name__)


class SessionManager:
    """Gestiona multiples sesiones Claude Code por chat_id."""

    def __init__(self):
        # chat_id -> {name -> ClaudeCodeSession}
        self._sessions: dict[int, dict[str, ClaudeCodeSession]] = {}
        # chat_id -> nombre de sesion activa
        self._active: dict[int, str] = {}
        # chat_id -> contador para nombres auto
        self._counters: dict[int, int] = {}

    def _next_name(self, chat_id: int) -> str:
        self._counters[chat_id] = self._counters.get(chat_id, 0) + 1
        return f"chat-{self._counters[chat_id]}"

    def new_session(
        self,
        chat_id: int,
        name: str | None = None,
        cwd: str | None = None,
        mode: str | None = None,
    ) -> ClaudeCodeSession:
        """Crea nueva sesion y la activa."""
        if chat_id not in self._sessions:
            self._sessions[chat_id] = {}

        if not name:
            name = self._next_name(chat_id)

        if name in self._sessions[chat_id]:
            raise ValueError(f"Ya existe sesion '{name}'. Usa /cswitch o elige otro nombre.")

        session = ClaudeCodeSession(
            name=name,
            cwd=cwd or CLAUDE_DEFAULT_CWD,
            permission_mode=mode or CLAUDE_DEFAULT_MODE,
        )

        self._sessions[chat_id][name] = session
        self._active[chat_id] = name

        logger.info(f"[chat={chat_id}] Nueva sesion: {name} (cwd={session.cwd}, mode={session.permission_mode})")
        return session

    def get_active(self, chat_id: int) -> ClaudeCodeSession | None:
        """Retorna sesion activa o None."""
        name = self._active.get(chat_id)
        if not name:
            return None
        sessions = self._sessions.get(chat_id, {})
        return sessions.get(name)

    def get_or_create(self, chat_id: int) -> ClaudeCodeSession:
        """Retorna sesion activa, crea una si no hay."""
        session = self.get_active(chat_id)
        if session:
            return session
        return self.new_session(chat_id)

    def switch(self, chat_id: int, name: str) -> ClaudeCodeSession:
        """Cambia sesion activa."""
        sessions = self._sessions.get(chat_id, {})
        if name not in sessions:
            available = ", ".join(sessions.keys()) if sessions else "(ninguna)"
            raise ValueError(f"Sesion '{name}' no existe. Disponibles: {available}")

        self._active[chat_id] = name
        return sessions[name]

    def list_sessions(self, chat_id: int) -> list[dict]:
        """Lista todas las sesiones del chat."""
        sessions = self._sessions.get(chat_id, {})
        active_name = self._active.get(chat_id)

        result = []
        for name, session in sessions.items():
            info = session.info()
            info["active"] = name == active_name
            result.append(info)
        return result

    async def destroy(self, chat_id: int, name: str | None = None):
        """Destruye una sesion. Si name=None, destruye la activa."""
        sessions = self._sessions.get(chat_id, {})
        if not name:
            name = self._active.get(chat_id)
        if not name or name not in sessions:
            return

        session = sessions.pop(name)
        await session.stop()

        # Si era la activa, activar otra o limpiar
        if self._active.get(chat_id) == name:
            if sessions:
                self._active[chat_id] = next(iter(sessions))
            else:
                self._active.pop(chat_id, None)

        logger.info(f"[chat={chat_id}] Sesion destruida: {name}")

    async def destroy_all(self):
        """Destruye todas las sesiones (shutdown)."""
        for chat_id in list(self._sessions.keys()):
            sessions = self._sessions.pop(chat_id, {})
            for session in sessions.values():
                await session.stop()
        self._active.clear()
        self._counters.clear()
        logger.info("Todas las sesiones Claude destruidas")


# Singleton
session_manager = SessionManager()
