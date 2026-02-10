#!/usr/bin/env bash
# =============================================================================
# build_all.sh - Сборка Apertium Kazakh FST анализатора
# =============================================================================
# Устанавливает HFST и Apertium из пакетов, 
# собирает apertium-kaz и создаёт HFST бинарник анализатора.
# =============================================================================

set -euo pipefail

# Определяем корень репозитория
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

# Директории
EXTERNAL_DIR="$REPO_ROOT/external"
BUILD_DIR="$REPO_ROOT/build"
OUT_DIR="$REPO_ROOT/out"

# Цвета для вывода
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

log_info() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

log_warn() {
    echo -e "${YELLOW}[WARN]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# =============================================================================
# 1. Установка системных зависимостей
# =============================================================================
install_system_deps() {
    log_info "Проверка и установка системных зависимостей..."
    
    DEPS=(
        git
        build-essential
        automake
        autoconf
        libtool
        pkg-config
        gawk
        # HFST - Helsinki Finite-State Transducer
        hfst
        libhfst-dev
        # Apertium и lttoolbox
        apertium
        apertium-dev
        apertium-lex-tools
        lttoolbox
        lttoolbox-dev
        # CG3 - Constraint Grammar
        cg3
        cg3-dev
        # Lexd
        lexd
        # XML
        libxml2-utils
    )
    
    MISSING_DEPS=()
    for dep in "${DEPS[@]}"; do
        if ! dpkg -s "$dep" &>/dev/null; then
            MISSING_DEPS+=("$dep")
        fi
    done
    
    if [ ${#MISSING_DEPS[@]} -gt 0 ]; then
        log_info "Устанавливаем недостающие пакеты: ${MISSING_DEPS[*]}"
        sudo apt-get update
        sudo apt-get install -y "${MISSING_DEPS[@]}"
    else
        log_info "Все системные зависимости уже установлены."
    fi
}

# =============================================================================
# 2. Создание директорий
# =============================================================================
create_directories() {
    log_info "Создание директорий..."
    mkdir -p "$EXTERNAL_DIR"
    mkdir -p "$BUILD_DIR"
    mkdir -p "$OUT_DIR"
}

# =============================================================================
# 3. Клонирование apertium-kaz
# =============================================================================
clone_apertium_kaz() {
    log_info "Клонирование apertium-kaz..."
    
    cd "$EXTERNAL_DIR"
    
    if [ ! -d "apertium-kaz" ]; then
        git clone --depth 1 https://github.com/apertium/apertium-kaz.git
    else
        log_info "apertium-kaz уже склонирован, обновляем..."
        cd apertium-kaz
        git pull || true
        cd ..
    fi
    
    cd "$REPO_ROOT"
}

# =============================================================================
# 4. Сборка apertium-kaz
# =============================================================================
build_apertium_kaz() {
    log_info "Сборка apertium-kaz..."
    
    cd "$EXTERNAL_DIR/apertium-kaz"
    
    # Проверяем, собран ли уже
    if [ -f "kaz.automorf.hfst" ]; then
        log_info "apertium-kaz уже собран. Пропускаем."
    else
        log_info "Конфигурация apertium-kaz..."
        
        if [ -f "autogen.sh" ]; then
            ./autogen.sh
        else
            autoreconf -fvi
        fi
        
        ./configure
        
        log_info "Компиляция apertium-kaz (это может занять несколько минут)..."
        make -j"$(nproc)"
    fi
    
    cd "$REPO_ROOT"
}

# =============================================================================
# 5. Копирование FST бинарника
# =============================================================================
copy_fst_binary() {
    log_info "Копирование FST бинарника..."
    
    APERTIUM_KAZ_DIR="$EXTERNAL_DIR/apertium-kaz"
    
    # Ищем HFST анализаторы
    ANALYZER_FILES=(
        "kaz.automorf.hfst"           # анализатор HFST
        "kaz.automorf.att.gz"         # ATT формат (сжатый)
        "kaz.automorf.bin"            # бинарный формат
    )
    
    FOUND=""
    for f in "${ANALYZER_FILES[@]}"; do
        if [ -f "$APERTIUM_KAZ_DIR/$f" ]; then
            FOUND="$APERTIUM_KAZ_DIR/$f"
            break
        fi
    done
    
    if [ -z "$FOUND" ]; then
        log_error "Не найден FST бинарник в $APERTIUM_KAZ_DIR"
        log_info "Доступные файлы:"
        ls -la "$APERTIUM_KAZ_DIR"/*.hfst "$APERTIUM_KAZ_DIR"/*.bin 2>/dev/null || true
        exit 1
    fi
    
    log_info "Найден FST: $FOUND"
    cp "$FOUND" "$OUT_DIR/kaz.automorf.hfst"
    
    # Также копируем генератор если есть
    if [ -f "$APERTIUM_KAZ_DIR/kaz.autogen.hfst" ]; then
        cp "$APERTIUM_KAZ_DIR/kaz.autogen.hfst" "$OUT_DIR/"
        log_info "Скопирован генератор: kaz.autogen.hfst"
    fi
    
    log_info "FST анализатор: $OUT_DIR/kaz.automorf.hfst"
    log_info "Размер: $(du -h "$OUT_DIR/kaz.automorf.hfst" | cut -f1)"
}

# =============================================================================
# 6. Вывод версий инструментов
# =============================================================================
print_versions() {
    log_info "Версии установленных инструментов:"
    echo "  hfst-lookup: $(hfst-lookup --version 2>&1 | head -1 || echo 'N/A')"
    echo "  hfst-proc: $(hfst-proc --version 2>&1 | head -1 || echo 'N/A')"
    echo "  lt-proc: $(lt-proc --version 2>&1 | head -1 || echo 'N/A')"
    echo "  cg-proc: $(cg-proc --version 2>&1 | head -1 || echo 'N/A')"
}

# =============================================================================
# Главная функция
# =============================================================================
main() {
    log_info "=========================================="
    log_info "Сборка Apertium Kazakh FST анализатора"
    log_info "=========================================="
    
    cd "$REPO_ROOT"
    
    # Шаг 1: Системные зависимости
    install_system_deps
    
    # Шаг 2: Создание директорий
    create_directories
    
    # Шаг 3: Клонирование apertium-kaz
    clone_apertium_kaz
    
    # Шаг 4: Сборка apertium-kaz
    build_apertium_kaz
    
    # Шаг 5: Копирование FST
    copy_fst_binary
    
    # Шаг 6: Версии
    print_versions
    
    log_info "=========================================="
    log_info "Сборка завершена успешно!"
    log_info "=========================================="
    echo ""
    log_info "FST анализатор: $OUT_DIR/kaz.automorf.hfst"
    echo ""
    log_info "Для тестирования выполните:"
    log_info "  ./tools/test.sh"
    echo ""
    log_info "Примеры использования:"
    log_info "  echo 'бардым' | hfst-lookup $OUT_DIR/kaz.automorf.hfst"
    log_info "  echo 'бардым' | hfst-proc -a $OUT_DIR/kaz.automorf.hfst"
}

main "$@"
