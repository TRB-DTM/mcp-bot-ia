import logging
import subprocess
from pathlib import Path
from glob import glob

logger = logging.getLogger(__name__)

# Buscar binario de claude code
_CLAUDE_CANDIDATES = [
    "/usr/local/bin/claude",
    "/usr/bin/claude",
    *sorted(glob("/home/travieso/.vscode/extensions/anthropic.claude-code-*/resources/native-binary/claude"), reverse=True),
    *sorted(glob("/home/travieso/.cursor/extensions/anthropic.claude-code-*/resources/native-binary/claude"), reverse=True),
]

CLAUDE_BIN = None
for c in _CLAUDE_CANDIDATES:
    if Path(c).is_file():
        CLAUDE_BIN = c
        break


def register(mcp):
    @mcp.tool()
    def ask_claude(prompt: str, project_dir: str = "", max_turns: int = 3) -> str:
        """Send a prompt to Claude Code CLI and return its response.
        prompt: the instruction for Claude Code (e.g. 'refactor the auth module', 'explain this codebase', 'fix the tests').
        project_dir: directory where Claude Code will work (e.g. '/home/travieso/0.1Proyectos-Pro/my-app'). If empty, uses current dir.
        max_turns: max agentic turns Claude can take (default 3, max 10).
        Claude Code can read, edit, create files, run commands, etc. in the given project directory.
        Use this tool when the user wants Claude to analyze, modify, or work on a project."""
        if not CLAUDE_BIN:
            return "Error: Claude Code CLI no encontrado en el sistema"

        if max_turns > 10:
            max_turns = 10

        cwd = None
        if project_dir:
            p = Path(project_dir).expanduser()
            if not p.is_dir():
                return f"Directorio no existe: {project_dir}"
            cwd = str(p)

        cmd = [
            CLAUDE_BIN,
            "-p", prompt,
            "--output-format", "text",
            "--max-turns", str(max_turns),
            "--dangerously-skip-permissions",
            "--bare",
        ]

        logger.info(f"Ejecutando Claude Code: cwd={cwd} prompt={prompt[:100]}")

        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=300,  # 5 minutos max
                cwd=cwd,
            )

            output = result.stdout.strip()
            if result.returncode != 0 and result.stderr:
                error = result.stderr.strip()[-500:]
                if output:
                    output += f"\n\n[stderr]: {error}"
                else:
                    output = f"Error de Claude Code: {error}"

            if not output:
                output = "(Claude Code no genero respuesta)"

            # Truncar si es muy largo para Telegram
            if len(output) > 3500:
                output = output[:3500] + "\n\n... [respuesta truncada]"

            return output

        except subprocess.TimeoutExpired:
            return "Timeout: Claude Code tardo mas de 5 minutos"
        except Exception as e:
            return f"Error ejecutando Claude Code: {e}"
