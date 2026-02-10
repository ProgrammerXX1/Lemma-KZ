#!/usr/bin/env bash
# =============================================================================
# run_api.sh - Запуск API сервера для Apertium Kazakh FST
# =============================================================================

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
API_DIR="$SCRIPT_DIR/../api"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
VENV_DIR="$REPO_ROOT/.venv"

# Цвета
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

log_info() { echo -e "${GREEN}[INFO]${NC} $1"; }
log_warn() { echo -e "${YELLOW}[WARN]${NC} $1"; }
log_error() { echo -e "${RED}[ERROR]${NC} $1"; }

# Проверка FST
if [ ! -f "$REPO_ROOT/out/kaz.automorf.hfst" ]; then
    log_error "FST анализатор не найден!"
    log_error "Сначала выполните: ./tools/build_all.sh"
    exit 1
fi

# Создание/активация виртуального окружения
if [ ! -d "$VENV_DIR" ]; then
    log_info "Создаём виртуальное окружение..."
    python3 -m venv "$VENV_DIR"
fi

source "$VENV_DIR/bin/activate"

# Проверка/установка зависимостей
if ! python3 -c "import fastapi" 2>/dev/null; then
    log_info "Устанавливаем Python зависимости..."
    pip install --upgrade pip
    pip install -r "$API_DIR/requirements.txt"
fi

# Параметры
HOST="${HOST:-0.0.0.0}"
PORT="${PORT:-8000}"
RELOAD="${RELOAD:-true}"

log_info "=========================================="
log_info "Apertium Kazakh FST API Server"
log_info "=========================================="
echo ""
log_info "FST Analyzer: $REPO_ROOT/out/kaz.automorf.hfst"
log_info "Swagger UI:   http://localhost:$PORT/docs"
log_info "ReDoc:        http://localhost:$PORT/redoc"
log_info "OpenAPI JSON: http://localhost:$PORT/openapi.json"
echo ""

cd "$API_DIR"

if [ "$RELOAD" = "true" ]; then
    python3 -m uvicorn server:app --host "$HOST" --port "$PORT" --reload
else
    python3 -m uvicorn server:app --host "$HOST" --port "$PORT"
fi
