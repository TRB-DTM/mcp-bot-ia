import json
import logging
import re
from pathlib import Path
import httpx
from bot.config import OLLAMA_URL, OLLAMA_MODEL, DEFAULT_THINKING_MODE
from bot import db

logger = logging.getLogger(__name__)

# Importar y registrar tools MCP para acceso directo
from mcp.server.fastmcp import FastMCP

_mcp = FastMCP("linux-tools")

from mcp_tools.tools import shell, files, process, system, screenshot, apps, claude, web, browser, github
shell.register(_mcp)
files.register(_mcp)
process.register(_mcp)
system.register(_mcp)
screenshot.register(_mcp)
apps.register(_mcp)
claude.register(_mcp)
web.register(_mcp)
browser.register(_mcp)
github.register(_mcp)


def _build_ollama_tools() -> list[dict]:
    """Construir la lista de tools en formato Ollama a partir de las tools registradas en FastMCP."""
    tools = []
    for name, tool in _mcp._tool_manager._tools.items():
        schema = tool.parameters.copy() if tool.parameters else {"type": "object", "properties": {}}
        # Quitar 'title' que Ollama no necesita
        schema.pop("title", None)
        for prop in schema.get("properties", {}).values():
            prop.pop("title", None)
        tools.append({
            "type": "function",
            "function": {
                "name": name,
                "description": tool.description or "",
                "parameters": schema,
            },
        })
    return tools


async def _call_tool(name: str, arguments: dict) -> str:
    """Ejecutar una tool MCP registrada directamente."""
    try:
        tool = _mcp._tool_manager._tools.get(name)
        if not tool:
            return f"Error: tool '{name}' no encontrada"
        result = await _mcp._tool_manager.call_tool(name, arguments)
        # Extraer texto del resultado
        if hasattr(result, '__iter__'):
            texts = []
            for item in result:
                if hasattr(item, 'text'):
                    texts.append(item.text)
                else:
                    texts.append(str(item))
            return "\n".join(texts) if texts else "Tool ejecutada sin output"
        return str(result)
    except Exception as e:
        logger.error(f"Error ejecutando tool {name}: {e}", exc_info=True)
        return f"Error ejecutando {name}: {e}"


# Cache de tools para Ollama
OLLAMA_TOOLS = _build_ollama_tools()
logger.info(f"Tools registradas para Ollama: {[t['function']['name'] for t in OLLAMA_TOOLS]}")

MAX_TOOL_ROUNDS = 5

PROJECTS_DIR = Path("/home/travieso/0.1Proyectos-Pro")
HOME_DIR = "/home/travieso"


def _build_system_prompt(chat_id: int) -> str:
    """Construir system prompt con contexto del sistema y proyectos disponibles."""
    # Listar proyectos disponibles
    projects = []
    if PROJECTS_DIR.is_dir():
        for d in sorted(PROJECTS_DIR.iterdir()):
            if d.is_dir() and not d.name.startswith("."):
                projects.append(f"  - {d.name} -> {d}")

    projects_list = "\n".join(projects) if projects else "  (sin proyectos)"

    return (
        f"Eres un asistente que controla el sistema Linux del usuario.\n"
        f"El chat_id del usuario es {chat_id}. "
        "Cuando uses take_screenshot, pasa este chat_id como parametro.\n\n"
        "REGLAS:\n"
        "- Ejecuta las herramientas directamente sin preguntar.\n"
        "- Cuando el usuario mencione un proyecto por nombre parcial, busca la coincidencia en la lista de abajo.\n"
        "- Si dice 'abre cursor en indrox', usa la ruta completa del proyecto Indrox.\n"
        "- Si dice 'preguntale a claude sobre panal', usa la ruta de Panal como project_dir.\n\n"
        f"HOME del usuario: {HOME_DIR}\n"
        f"Directorio de proyectos: {PROJECTS_DIR}\n\n"
        f"Proyectos disponibles:\n{projects_list}"
    )


class AIClient:
    def __init__(self):
        self.ollama_url = OLLAMA_URL
        self.model = OLLAMA_MODEL
        self._thinking: dict[int, bool] = {}

    def get_thinking(self, chat_id: int) -> bool:
        return self._thinking.get(chat_id, DEFAULT_THINKING_MODE)

    def set_thinking(self, chat_id: int, enabled: bool):
        self._thinking[chat_id] = enabled

    async def chat(self, chat_id: int, message: str) -> str:
        """Enviar mensaje a Ollama con soporte de tool calling directo."""
        await db.save_message(chat_id, "user", message)

        history = await db.get_history(chat_id, limit=20)

        # System prompt con contexto del sistema
        system_msg = {
            "role": "system",
            "content": _build_system_prompt(chat_id),
        }
        messages = [system_msg] + history

        thinking = self.get_thinking(chat_id)

        async with httpx.AsyncClient(timeout=180.0) as client:
            for round_num in range(MAX_TOOL_ROUNDS):
                resp = await client.post(
                    f"{self.ollama_url}/api/chat",
                    json={
                        "model": self.model,
                        "messages": messages,
                        "stream": False,
                        "think": thinking,
                        "tools": OLLAMA_TOOLS,
                    },
                )
                resp.raise_for_status()
                result = resp.json()

                msg = result.get("message", {})
                content = msg.get("content", "")
                tool_calls = msg.get("tool_calls", [])

                logger.info(
                    f"[chat_id={chat_id}] round={round_num} content_len={len(content)} "
                    f"tool_calls={len(tool_calls)} preview={repr(content[:100])}"
                )

                if not tool_calls:
                    # Sin tool calls, respuesta final
                    break

                # Ejecutar tool calls
                messages.append({"role": "assistant", "content": content, "tool_calls": tool_calls})

                for tc in tool_calls:
                    fn = tc.get("function", {})
                    tool_name = fn.get("name", "")
                    arguments = fn.get("arguments", {})

                    logger.info(f"[chat_id={chat_id}] Ejecutando tool: {tool_name}({arguments})")
                    tool_result = await _call_tool(tool_name, arguments)
                    logger.info(f"[chat_id={chat_id}] Tool result: {repr(tool_result[:200])}")

                    messages.append({"role": "tool", "content": tool_result})

        full_content = content

        # Strip <think>...</think> blocks
        clean_msg = re.sub(r"<think>.*?</think>\s*", "", full_content, flags=re.DOTALL).strip()

        if not clean_msg:
            logger.warning(f"[chat_id={chat_id}] Respuesta vacia. Raw: {repr(full_content[:500])}")
            clean_msg = "(El modelo no genero respuesta visible. Intenta reformular tu mensaje.)"

        await db.save_message(chat_id, "assistant", clean_msg)
        return clean_msg

    async def clear(self, chat_id: int):
        await db.clear_history(chat_id)
