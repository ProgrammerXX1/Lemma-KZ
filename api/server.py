#!/usr/bin/env python3
"""
Apertium Kazakh FST Morphological Analyzer API

FastAPI сервер с OpenAPI/Swagger UI для морфологического анализа казахского языка.
"""

import os
import re
import subprocess
from pathlib import Path
from typing import Optional
from functools import lru_cache

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

# Определяем пути
SCRIPT_DIR = Path(__file__).parent
REPO_ROOT = SCRIPT_DIR.parent
FST_ANALYZER = REPO_ROOT / "out" / "kaz.automorf.hfst"
FST_GENERATOR = REPO_ROOT / "out" / "kaz.autogen.hfst"

# FastAPI приложение
app = FastAPI(
    title="Apertium Kazakh Morphological Analyzer",
    description="""
## Морфологический анализатор казахского языка

API для морфологического анализа и генерации форм казахского языка 
на основе Apertium FST.

### Возможности:
- **Анализ** — получение всех возможных морфологических разборов слова
- **Лемматизация** — извлечение леммы (базовой формы) слова
- **Генерация** — создание словоформы из леммы и тегов
- **Batch-обработка** — анализ нескольких слов за один запрос

### Формат тегов:
- `<n>` — существительное
- `<v>` — глагол
- `<adj>` — прилагательное
- `<np>` — имя собственное
- `<pl>` — множественное число
- `<sg>` — единственное число
- `<nom>`, `<gen>`, `<dat>`, `<acc>`, `<loc>`, `<abl>` — падежи
- `<p1>`, `<p2>`, `<p3>` — лицо
- `<ifi>` — прошедшее время
- `<aor>` — настоящее/будущее время
    """,
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
)

# CORS для доступа из браузера
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# =============================================================================
# Pydantic модели
# =============================================================================

class MorphAnalysis(BaseModel):
    """Один вариант морфологического разбора"""
    lemma: str = Field(..., description="Лемма (базовая форма)")
    tags: list[str] = Field(..., description="Морфологические теги")
    full_analysis: str = Field(..., description="Полный разбор (лемма + теги)")
    weight: float = Field(..., description="Вес (0.0 = стандартный, inf = unknown)")

    class Config:
        json_schema_extra = {
            "example": {
                "lemma": "бар",
                "tags": ["v", "iv", "ifi", "p1", "sg"],
                "full_analysis": "бар<v><iv><ifi><p1><sg>",
                "weight": 0.0
            }
        }


class AnalyzeResponse(BaseModel):
    """Ответ на запрос анализа слова"""
    word: str = Field(..., description="Исходное слово")
    analyses: list[MorphAnalysis] = Field(..., description="Варианты разбора")
    is_unknown: bool = Field(..., description="Слово не найдено в словаре")
    candidates_count: int = Field(..., description="Количество кандидатов")


class LemmatizeResponse(BaseModel):
    """Ответ на запрос лемматизации"""
    word: str = Field(..., description="Исходное слово")
    lemmas: list[str] = Field(..., description="Возможные леммы (уникальные)")
    primary_lemma: Optional[str] = Field(None, description="Основная лемма (первый кандидат)")
    is_unknown: bool = Field(..., description="Слово не найдено в словаре")


class GenerateResponse(BaseModel):
    """Ответ на запрос генерации"""
    input: str = Field(..., description="Входные данные (лемма + теги)")
    forms: list[str] = Field(..., description="Сгенерированные формы")
    is_unknown: bool = Field(..., description="Не удалось сгенерировать")


class BatchAnalyzeRequest(BaseModel):
    """Запрос на batch-анализ"""
    words: list[str] = Field(..., description="Список слов для анализа", max_length=1000)


class BatchAnalyzeResponse(BaseModel):
    """Ответ на batch-анализ"""
    results: list[AnalyzeResponse] = Field(..., description="Результаты анализа")
    total_words: int = Field(..., description="Всего слов")
    unknown_count: int = Field(..., description="Количество unknown слов")


class HealthResponse(BaseModel):
    """Ответ на health check"""
    status: str
    analyzer_available: bool
    generator_available: bool
    analyzer_size_mb: Optional[float] = None


# =============================================================================
# Утилиты
# =============================================================================

def check_fst_available() -> tuple[bool, bool]:
    """Проверяет доступность FST файлов"""
    analyzer_ok = FST_ANALYZER.exists()
    generator_ok = FST_GENERATOR.exists()
    return analyzer_ok, generator_ok


def parse_hfst_output(output: str) -> list[tuple[str, str, float]]:
    """
    Парсит вывод hfst-lookup.
    
    Формат: word\tanalysis\tweight
    
    Returns:
        list of (word, analysis, weight)
    """
    results = []
    for line in output.strip().split('\n'):
        if not line or line.startswith('hfst-lookup'):
            continue
        parts = line.split('\t')
        if len(parts) >= 3:
            word = parts[0]
            analysis = parts[1]
            try:
                weight = float(parts[2])
            except ValueError:
                weight = float('inf')
            results.append((word, analysis, weight))
        elif len(parts) == 2:
            # Некоторые версии hfst могут не выводить вес
            results.append((parts[0], parts[1], 0.0))
    return results


def parse_analysis(analysis: str) -> tuple[str, list[str]]:
    """
    Парсит строку анализа вида: lemma<tag1><tag2>...
    
    Returns:
        (lemma, [tag1, tag2, ...])
    """
    if '+?' in analysis:
        # Unknown word
        return analysis.replace('+?', ''), []
    
    # Находим все теги в угловых скобках
    tags = re.findall(r'<([^>]+)>', analysis)
    
    # Лемма — всё до первого тега
    lemma_match = re.match(r'^([^<]+)', analysis)
    lemma = lemma_match.group(1) if lemma_match else analysis
    
    # Обработка составных форм (с +)
    if '+' in lemma:
        lemma = lemma.split('+')[0]
    
    return lemma, tags


@lru_cache(maxsize=10000)
def analyze_word_cached(word: str) -> str:
    """Кэшированный вызов hfst-lookup"""
    result = subprocess.run(
        ['hfst-lookup', '-q', str(FST_ANALYZER)],
        input=word,
        capture_output=True,
        text=True,
        timeout=10
    )
    return result.stdout


def analyze_word(word: str) -> AnalyzeResponse:
    """Анализирует одно слово"""
    try:
        output = analyze_word_cached(word)
    except subprocess.TimeoutExpired:
        raise HTTPException(status_code=504, detail="Analysis timeout")
    except FileNotFoundError:
        raise HTTPException(status_code=503, detail="hfst-lookup not found")
    
    parsed = parse_hfst_output(output)
    
    analyses = []
    is_unknown = False
    
    for _, analysis, weight in parsed:
        if '+?' in analysis:
            is_unknown = True
            continue
        
        lemma, tags = parse_analysis(analysis)
        analyses.append(MorphAnalysis(
            lemma=lemma,
            tags=tags,
            full_analysis=analysis,
            weight=weight
        ))
    
    # Если нет валидных анализов, значит слово unknown
    if not analyses and parsed:
        is_unknown = True
    
    return AnalyzeResponse(
        word=word,
        analyses=analyses,
        is_unknown=is_unknown,
        candidates_count=len(analyses)
    )


# =============================================================================
# API Endpoints
# =============================================================================

@app.get("/", tags=["Info"])
async def root():
    """Корневой эндпоинт — редирект на документацию"""
    return {
        "message": "Apertium Kazakh Morphological Analyzer API",
        "docs": "/docs",
        "redoc": "/redoc",
        "health": "/health"
    }


@app.get("/health", response_model=HealthResponse, tags=["Info"])
async def health_check():
    """Проверка состояния сервиса"""
    analyzer_ok, generator_ok = check_fst_available()
    
    analyzer_size = None
    if analyzer_ok:
        analyzer_size = round(FST_ANALYZER.stat().st_size / (1024 * 1024), 2)
    
    return HealthResponse(
        status="ok" if analyzer_ok else "degraded",
        analyzer_available=analyzer_ok,
        generator_available=generator_ok,
        analyzer_size_mb=analyzer_size
    )


@app.get("/analyze", response_model=AnalyzeResponse, tags=["Analysis"])
async def analyze(
    word: str = Query(..., description="Слово для анализа", example="бардым")
):
    """
    Морфологический анализ слова
    
    Возвращает все возможные морфологические разборы слова.
    Каждый разбор содержит лемму и морфологические теги.
    
    **Примеры:**
    - `бардым` → бар<v><iv><ifi><p1><sg> (глагол "идти", прош.вр., 1л.ед.ч.)
    - `кітаптар` → кітап<n><pl><nom> (существительное "книга", мн.ч.)
    - `Қазақстан` → Қазақстан<np><top><nom> (топоним)
    """
    analyzer_ok, _ = check_fst_available()
    if not analyzer_ok:
        raise HTTPException(
            status_code=503, 
            detail="FST analyzer not available. Run build_all.sh first."
        )
    
    return analyze_word(word)


@app.get("/lemmatize", response_model=LemmatizeResponse, tags=["Analysis"])
async def lemmatize(
    word: str = Query(..., description="Слово для лемматизации", example="кітаптар")
):
    """
    Лемматизация слова
    
    Возвращает возможные леммы (базовые формы) слова.
    При наличии нескольких вариантов разбора возвращается несколько лемм.
    """
    result = analyze_word(word)
    
    # Извлекаем уникальные леммы
    lemmas = list(dict.fromkeys(a.lemma for a in result.analyses))
    
    return LemmatizeResponse(
        word=word,
        lemmas=lemmas,
        primary_lemma=lemmas[0] if lemmas else None,
        is_unknown=result.is_unknown
    )


@app.get("/generate", response_model=GenerateResponse, tags=["Generation"])
async def generate(
    lemma_tags: str = Query(
        ..., 
        description="Лемма с тегами", 
        example="кітап<n><pl><loc>"
    )
):
    """
    Генерация словоформы
    
    Генерирует словоформу из леммы и морфологических тегов.
    
    **Формат входа:** `лемма<тег1><тег2>...`
    
    **Примеры:**
    - `кітап<n><pl><loc>` → кітаптерде (книга, мн.ч., местный падеж)
    - `бар<v><iv><ifi><p1><sg>` → бардым (идти, прош.вр., 1л.ед.ч.)
    """
    _, generator_ok = check_fst_available()
    if not generator_ok:
        raise HTTPException(
            status_code=503, 
            detail="FST generator not available."
        )
    
    try:
        result = subprocess.run(
            ['hfst-lookup', '-q', str(FST_GENERATOR)],
            input=lemma_tags,
            capture_output=True,
            text=True,
            timeout=10
        )
    except subprocess.TimeoutExpired:
        raise HTTPException(status_code=504, detail="Generation timeout")
    except FileNotFoundError:
        raise HTTPException(status_code=503, detail="hfst-lookup not found")
    
    parsed = parse_hfst_output(result.stdout)
    
    forms = []
    is_unknown = False
    
    for _, form, _ in parsed:
        if '+?' in form:
            is_unknown = True
        else:
            forms.append(form)
    
    return GenerateResponse(
        input=lemma_tags,
        forms=forms,
        is_unknown=is_unknown or not forms
    )


@app.post("/analyze/batch", response_model=BatchAnalyzeResponse, tags=["Analysis"])
async def analyze_batch(request: BatchAnalyzeRequest):
    """
    Batch-анализ нескольких слов
    
    Анализирует список слов за один запрос.
    Максимум 1000 слов.
    """
    analyzer_ok, _ = check_fst_available()
    if not analyzer_ok:
        raise HTTPException(
            status_code=503, 
            detail="FST analyzer not available."
        )
    
    results = []
    unknown_count = 0
    
    for word in request.words:
        result = analyze_word(word)
        results.append(result)
        if result.is_unknown:
            unknown_count += 1
    
    return BatchAnalyzeResponse(
        results=results,
        total_words=len(request.words),
        unknown_count=unknown_count
    )


@app.get("/analyze/text", tags=["Analysis"])
async def analyze_text(
    text: str = Query(..., description="Текст для анализа", example="Мен мектепке бардым")
):
    """
    Анализ текста
    
    Разбивает текст на слова и анализирует каждое.
    Возвращает результаты для всех слов.
    """
    # Простая токенизация по пробелам и пунктуации
    words = re.findall(r'[\w\u0400-\u04FF]+', text, re.UNICODE)
    
    if not words:
        return {"text": text, "words": [], "analyses": []}
    
    analyzer_ok, _ = check_fst_available()
    if not analyzer_ok:
        raise HTTPException(status_code=503, detail="FST analyzer not available.")
    
    analyses = [analyze_word(word) for word in words]
    
    return {
        "text": text,
        "words": words,
        "analyses": analyses,
        "total_words": len(words),
        "unknown_count": sum(1 for a in analyses if a.is_unknown)
    }


# =============================================================================
# Запуск
# =============================================================================

if __name__ == "__main__":
    import uvicorn
    
    print(f"FST Analyzer: {FST_ANALYZER}")
    print(f"FST Generator: {FST_GENERATOR}")
    
    analyzer_ok, generator_ok = check_fst_available()
    print(f"Analyzer available: {analyzer_ok}")
    print(f"Generator available: {generator_ok}")
    
    if not analyzer_ok:
        print("\n⚠️  WARNING: FST analyzer not found!")
        print("Run ./tools/build_all.sh first.\n")
    
    uvicorn.run(
        "server:app",
        host="0.0.0.0",
        port=8000,
        reload=True
    )
