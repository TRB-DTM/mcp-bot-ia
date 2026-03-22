import os
import logging
from glob import glob
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

# --- Deteccion del binario Claude Code ---
_CLAUDE_CANDIDATES = [
    "/usr/local/bin/claude",
    "/usr/bin/claude",
    *sorted(
        glob("/home/travieso/.vscode/extensions/anthropic.claude-code-*/resources/native-binary/claude"),
        reverse=True,
    ),
    *sorted(
        glob("/home/travieso/.cursor/extensions/anthropic.claude-code-*/resources/native-binary/claude"),
        reverse=True,
    ),
]


def _detect_claude_bin() -> str | None:
    env_bin = os.environ.get("CLAUDE_BIN", "")
    if env_bin:
        p = Path(env_bin)
        if p.is_file():
            return str(p)
        logger.warning(f"CLAUDE_BIN={env_bin} no existe, intentando auto-deteccion")

    for candidate in _CLAUDE_CANDIDATES:
        if Path(candidate).is_file():
            logger.info(f"Claude Code encontrado: {candidate}")
            return candidate

    logger.warning("Claude Code CLI no encontrado en el sistema")
    return None


CLAUDE_BIN = _detect_claude_bin()

# --- Configuracion ---
CLAUDE_DEFAULT_MODE = os.environ.get("CLAUDE_DEFAULT_MODE", "auto")
CLAUDE_MAX_TURNS = int(os.environ.get("CLAUDE_MAX_TURNS", "20"))
CLAUDE_DEFAULT_CWD = os.environ.get("CLAUDE_DEFAULT_CWD", "/home/travieso/0.1Proyectos-Pro")
CLAUDE_TIMEOUT = int(os.environ.get("CLAUDE_TIMEOUT", "600"))  # 10 min

# Mapeo de modos amigables -> permission-mode CLI
MODE_MAP = {
    "plan": "plan",
    "edit": "acceptEdits",
    "auto": "bypassPermissions",
    "ask": "default",
}
