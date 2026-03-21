#!/bin/bash
PROJECT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$PROJECT_DIR"

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

ok()   { echo -e "  ${GREEN}[OK]${NC} $1"; }
fail() { echo -e "  ${RED}[FAIL]${NC} $1"; }
info() { echo -e "  ${YELLOW}[...]${NC} $1"; }

check_fail() {
    local name="$1" log="$2"
    fail "$name"
    if [ -f "$log" ]; then
        echo -e "${RED}--- Ultimas lineas de $log ---${NC}"
        tail -15 "$log"
        echo -e "${RED}--- Fin log ---${NC}"
    fi
    exit 1
}

echo ""
echo "========================================="
echo "  MCP Bot IA - Arranque completo"
echo "========================================="
echo ""

# -- Matar procesos anteriores --
pkill -f "python.*-m bot.main" 2>/dev/null
pkill -f "ollama-mcp-bridge" 2>/dev/null
sleep 1

# =============================================
# 1. Ollama (nativo)
# =============================================
echo "[1/4] Ollama"
if curl -s http://localhost:11434/api/version > /dev/null 2>&1; then
    ok "Ollama ya esta corriendo"
else
    info "Iniciando Ollama..."
    ollama serve > /tmp/mcp-ollama.log 2>&1 &
    for i in $(seq 1 15); do
        sleep 1
        if curl -s http://localhost:11434/api/version > /dev/null 2>&1; then
            break
        fi
    done
    if curl -s http://localhost:11434/api/version > /dev/null 2>&1; then
        ok "Ollama iniciado"
    else
        check_fail "Ollama no arranco" "/tmp/mcp-ollama.log"
    fi
fi

# Verificar modelo
MODEL=$(grep OLLAMA_MODEL "$PROJECT_DIR/.env" 2>/dev/null | cut -d= -f2)
MODEL=${MODEL:-qwen3:8b}
if ollama list 2>/dev/null | grep -q "$MODEL"; then
    ok "Modelo $MODEL disponible"
else
    fail "Modelo $MODEL no encontrado. Ejecuta: ollama pull $MODEL"
    exit 1
fi

# =============================================
# 2. PostgreSQL (Docker)
# =============================================
echo "[2/4] PostgreSQL"
if docker ps --format '{{.Names}}' 2>/dev/null | grep -q "mcp-bot-db"; then
    # Ya corriendo, verificar que responde
    if docker exec mcp-bot-db pg_isready -U mcp_bot > /dev/null 2>&1; then
        ok "PostgreSQL ya esta corriendo"
    else
        info "Contenedor existe pero DB no responde, esperando..."
        for i in $(seq 1 10); do
            sleep 1
            if docker exec mcp-bot-db pg_isready -U mcp_bot > /dev/null 2>&1; then
                break
            fi
        done
        if docker exec mcp-bot-db pg_isready -U mcp_bot > /dev/null 2>&1; then
            ok "PostgreSQL listo"
        else
            check_fail "PostgreSQL no responde" ""
        fi
    fi
else
    info "Levantando contenedor PostgreSQL..."
    docker compose -f ia/docker-compose.yml up -d > /tmp/mcp-db.log 2>&1
    if [ $? -ne 0 ]; then
        check_fail "Docker compose fallo" "/tmp/mcp-db.log"
    fi
    for i in $(seq 1 15); do
        sleep 1
        if docker exec mcp-bot-db pg_isready -U mcp_bot > /dev/null 2>&1; then
            break
        fi
    done
    if docker exec mcp-bot-db pg_isready -U mcp_bot > /dev/null 2>&1; then
        ok "PostgreSQL iniciado"
    else
        check_fail "PostgreSQL no arranco" "/tmp/mcp-db.log"
    fi
fi

# =============================================
# 3. Bot Telegram (con MCP tools integradas, sin bridge)
# =============================================
echo "[3/3] Bot Telegram"
info "Iniciando bot..."
nohup "$PROJECT_DIR/venv/bin/python3" -m bot.main > /tmp/mcp-bot.log 2>&1 &
BOT_PID=$!
sleep 3

if kill -0 $BOT_PID 2>/dev/null; then
    if grep -q "Application started" /tmp/mcp-bot.log 2>/dev/null; then
        ok "Bot corriendo (PID: $BOT_PID)"
    else
        # Proceso vivo pero sin confirmar inicio, esperar un poco mas
        sleep 2
        if grep -q "Application started" /tmp/mcp-bot.log 2>/dev/null; then
            ok "Bot corriendo (PID: $BOT_PID)"
        else
            check_fail "Bot inicio pero no confirmo conexion" "/tmp/mcp-bot.log"
        fi
    fi
else
    check_fail "Bot se cerro inesperadamente" "/tmp/mcp-bot.log"
fi

# =============================================
# Resumen
# =============================================
DB_PORT=$(grep DB_PORT "$PROJECT_DIR/.env" 2>/dev/null | cut -d= -f2)
DB_PORT=${DB_PORT:-5460}

echo ""
echo "========================================="
echo -e "  ${GREEN}Todo corriendo${NC}"
echo "========================================="
echo ""
echo "  Ollama:     http://localhost:11434 ($MODEL)"
echo "  PostgreSQL: localhost:$DB_PORT"
echo "  Bot:        polling Telegram (MCP tools integradas)"
echo ""
echo "  Logs:"
echo "    tail -f /tmp/mcp-bot.log"
echo ""
echo "  Parar todo: ./stop.sh"
echo ""
