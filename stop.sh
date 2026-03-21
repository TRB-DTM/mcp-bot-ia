#!/bin/bash
PROJECT_DIR="$(cd "$(dirname "$0")" && pwd)"

RED='\033[0;31m'
GREEN='\033[0;32m'
NC='\033[0m'

ok()   { echo -e "  ${GREEN}[OK]${NC} $1"; }
skip() { echo -e "  ${RED}[--]${NC} $1"; }

echo ""
echo "========================================="
echo "  MCP Bot IA - Parando todo"
echo "========================================="
echo ""

# 1. Bot Telegram
echo "[1/3] Bot Telegram"
if pkill -f "python.*-m bot.main" 2>/dev/null; then
    ok "Bot parado"
else
    skip "Bot no estaba corriendo"
fi

# Limpiar bridge si quedó corriendo
pkill -f "ollama-mcp-bridge" 2>/dev/null

# 2. PostgreSQL (Docker)
echo "[2/3] PostgreSQL"
if docker ps --format '{{.Names}}' 2>/dev/null | grep -q "mcp-bot-db"; then
    docker compose -f "$PROJECT_DIR/ia/docker-compose.yml" down > /dev/null 2>&1
    ok "PostgreSQL parado"
else
    skip "PostgreSQL no estaba corriendo"
fi

# 3. Ollama
echo "[3/3] Ollama"
if pgrep -x "ollama" > /dev/null 2>/dev/null; then
    pkill -x "ollama" 2>/dev/null
    ok "Ollama parado"
else
    if systemctl is-active --quiet ollama 2>/dev/null; then
        skip "Ollama corre como servicio (usa: sudo systemctl stop ollama)"
    else
        skip "Ollama no estaba corriendo"
    fi
fi

echo ""
echo "========================================="
echo -e "  ${GREEN}Todo parado${NC}"
echo "========================================="
echo ""
