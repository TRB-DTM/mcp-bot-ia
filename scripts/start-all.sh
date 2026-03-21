#!/bin/bash
set -e

PROJECT_DIR="/home/travieso/0.1Proyectos-Pro/mcp-bot-ia"
cd "$PROJECT_DIR"

echo "=== MCP Bot IA - Inicio ==="

# 1. Contenedores Docker (Ollama + PostgreSQL)
echo "[1/3] Levantando contenedores Docker..."
docker compose -f ia/docker-compose.yml up -d

echo "  Esperando a que PostgreSQL este listo..."
until docker exec mcp-bot-db pg_isready -U mcp_bot > /dev/null 2>&1; do
    sleep 1
done
echo "  PostgreSQL listo."

echo "  Esperando a que Ollama este listo..."
until curl -s http://localhost:11434/api/version > /dev/null 2>&1; do
    sleep 2
done
echo "  Ollama listo."

# 2. Bridge
echo "[2/3] Iniciando MCP Bridge..."
nohup bash bridge/start.sh > /tmp/mcp-bridge.log 2>&1 &
BRIDGE_PID=$!
echo "  Bridge PID: $BRIDGE_PID (log: /tmp/mcp-bridge.log)"
sleep 3

# 3. Bot Telegram
echo "[3/3] Iniciando Bot Telegram..."
nohup "$PROJECT_DIR/venv/bin/python3" -m bot.main > /tmp/mcp-bot.log 2>&1 &
BOT_PID=$!
echo "  Bot PID: $BOT_PID (log: /tmp/mcp-bot.log)"

echo ""
echo "=== Todo arrancado ==="
echo "  Ollama:     http://localhost:11434"
echo "  Bridge:     http://localhost:8000"
echo "  PostgreSQL: localhost:5432"
echo "  Bot:        polling Telegram"
echo ""
echo "  Logs:"
echo "    tail -f /tmp/mcp-bridge.log"
echo "    tail -f /tmp/mcp-bot.log"
echo ""
echo "  Para parar: bash scripts/stop-all.sh"
