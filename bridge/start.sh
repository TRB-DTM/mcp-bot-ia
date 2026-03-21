#!/bin/bash
set -e

PROJECT_DIR="/home/travieso/0.1Proyectos-Pro/mcp-bot-ia"
cd "$PROJECT_DIR"

source venv/bin/activate

echo "Iniciando ollama-mcp-bridge..."
echo "  Config: bridge/mcp-config.json"
echo "  Ollama: http://localhost:11434"
echo "  Puerto: 8000"

ollama-mcp-bridge \
    --config bridge/mcp-config.json \
    --port 8000 \
    --ollama-url http://localhost:11434 \
    --max-tool-rounds 5
