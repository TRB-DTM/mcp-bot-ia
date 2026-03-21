#!/bin/bash
set -e

echo "Esperando a que Ollama este listo..."
until curl -s http://localhost:11434/api/version > /dev/null 2>&1; do
    sleep 2
    echo "  ...esperando"
done

echo "Descargando qwen3:8b (puede tardar varios minutos)..."
docker exec mcp-bot-ollama ollama pull qwen3:8b

echo "Creando modelo custom mcp-assistant..."
docker exec mcp-bot-ollama ollama create mcp-assistant -f /root/.ollama/Modelfile

echo "Listo. Modelo disponible:"
docker exec mcp-bot-ollama ollama list
