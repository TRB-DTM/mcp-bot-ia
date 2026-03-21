#!/bin/bash

PROJECT_DIR="/home/travieso/0.1Proyectos-Pro/mcp-bot-ia"

echo "=== MCP Bot IA - Parando ==="

# Bot
echo "Parando Bot Telegram..."
pkill -f "python3 -m bot.main" 2>/dev/null && echo "  Bot parado." || echo "  Bot no estaba corriendo."

# Bridge
echo "Parando MCP Bridge..."
pkill -f "ollama-mcp-bridge" 2>/dev/null && echo "  Bridge parado." || echo "  Bridge no estaba corriendo."

# Contenedores
echo "Parando contenedores Docker..."
docker compose -f "$PROJECT_DIR/ia/docker-compose.yml" down

echo ""
echo "=== Todo parado ==="
