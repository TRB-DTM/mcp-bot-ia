# MCP-BOT-IA - Decisiones y Notas

## Arquitectura

- **Pipeline**: Telegram → Bot Python → ollama-mcp-bridge → Ollama (Docker) → MCP Server → Linux
- **ollama-mcp-bridge** es el puente clave (paquete pip, no codigo custom)
- **MCP server** usa FastMCP (Python `mcp` package) con transporte stdio
- **Ollama** corre en Docker con GPU passthrough
- **PostgreSQL** en Docker para historial y logs

## Modelo

- **Qwen3 8B (Q4_K_M)** - mejor tool calling F1: 0.933
- Modelfile custom con system prompt para Telegram (respuestas cortas, mobile-friendly)
- Offloading parcial GPU+RAM automatico con 4GB VRAM

## Seguridad

- Whitelist de binarios (no blacklist-first)
- Blacklist de patrones peligrosos (sudo, rm -rf /, reboot, etc.)
- Escritura limitada a ~/0.1Proyectos-Pro y /tmp/mcp-bot
- Telegram acceso por whitelist de chat IDs (soporta 2+ chats)

## Stack

- Python 3.13, venv aislado
- python-telegram-bot 22.7+
- mcp 1.26.0 (FastMCP)
- ollama-mcp-bridge
- asyncpg para PostgreSQL
- Docker Compose para Ollama + PostgreSQL

## Decisiones

- [2026-03-20] Bot y bridge corren en host (no Docker) para acceso directo a filesystem
- [2026-03-20] Sin streaming a Telegram - mas simple, latencia aceptable
- [2026-03-20] PostgreSQL para persistir historial por chat (soporta multiples chats)
- [2026-03-20] ollama-mcp-bridge en vez de bridge custom - ya maneja el loop de tool calls

## Pendiente (lo hace el usuario)

- [ ] Instalar drivers NVIDIA (`sudo apt install nvidia-driver` + reboot)
- [ ] Levantar contenedores: `docker compose -f ia/docker-compose.yml up -d`
- [ ] Descargar modelo: `bash ia/pull-model.sh`
- [ ] Crear bot en @BotFather y poner token en .env
- [ ] Obtener chat IDs (/id en el bot) y ponerlos en .env
- [ ] Instalar ollama-mcp-bridge: `pip install ollama-mcp-bridge` (en el venv)
