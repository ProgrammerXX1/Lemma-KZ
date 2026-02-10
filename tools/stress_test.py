#!/usr/bin/env python3
"""
Стресс-тест казахского FST-анализатора на 200+ сложных словах.
Экспорт результатов в Excel.
"""

import requests
import pandas as pd
from typing import List, Dict, Any
import time

API_URL = "http://localhost:8000"

# === ТЕСТОВЫЕ СЛОВА ПО КАТЕГОРИЯМ ===

# 1. Простые слова (baseline)
SIMPLE_WORDS = [
    "бала", "ана", "әке", "үй", "су", "от", "жер", "көк", "ақ", "қара",
    "жақсы", "жаман", "үлкен", "кіші", "жаңа", "ескі", "бір", "екі", "үш", "төрт",
]

# 2. Сложная морфология (много аффиксов)
COMPLEX_MORPHOLOGY = [
    "мектептерімізде", "кітапханаларыңызда", "университеттеріміздің",
    "оқушыларымыздың", "мұғалімдеріңізге", "студенттерімізбен",
    "достарыңызға", "ағаларыңыздан", "әпкелерімізді", "інілеріңізден",
    "қарындастарымыздың", "жиендерімізге", "немерелеріңізбен",
    "балаларымыздан", "еркектеріміздің", "әйелдеріңіздің",
    "адамдарымызға", "жануарларыңызды", "құстарымыздан", "балықтарыңызбен",
]

# 3. Глаголы с разными временами и лицами
VERB_FORMS = [
    "бардым", "бардың", "барды", "бардық", "бардыңдар", "барды",
    "барамын", "барасың", "барады", "барамыз", "барасыңдар", "барады",
    "барған", "барғанмын", "барғансың", "барғанбыз",
    "баратын", "баратынмын", "баратынсың", "баратынбыз",
    "барар", "барармын", "барарсың", "барарбыз",
    "келдім", "келдің", "келді", "келдік", "келдіңдер",
    "жаздым", "жаздың", "жазды", "жаздық", "жаздыңдар",
    "оқыдым", "оқыдың", "оқыды", "оқыдық", "оқыдыңдар",
]

# 4. Причастия и деепричастия
PARTICIPLES = [
    "барған", "келген", "жазған", "оқыған", "айтқан", "көрген",
    "барып", "келіп", "жазып", "оқып", "айтып", "көріп",
    "бара", "келе", "жаза", "оқи", "айта", "көре",
    "баратын", "келетін", "жазатын", "оқитын", "айтатын", "көретін",
    "барушы", "келуші", "жазушы", "оқушы", "айтушы", "көруші",
]

# 5. Собственные имена (топонимы, антропонимы)
PROPER_NOUNS = [
    "Қазақстан", "Алматы", "Астана", "Шымкент", "Қарағанды",
    "Ақтөбе", "Атырау", "Маңғыстау", "Түркістан", "Қызылорда",
    "Абай", "Мұхтар", "Ғабит", "Жамбыл", "Қасым", "Сәкен",
    "Айгүл", "Гүлнар", "Дінара", "Жанар", "Мәдина", "Нұргүл",
    "Еуразия", "Қытай", "Ресей", "Өзбекстан", "Түркия", "Монғолия",
]

# 6. Заимствования (русские, арабские, персидские)
LOANWORDS = [
    "компьютер", "телефон", "интернет", "университет", "институт",
    "демократия", "экономика", "политика", "философия", "математика",
    "мәдениет", "ғылым", "тарих", "дін", "әдебиет",
    "кітап", "қалам", "дәптер", "мектеп", "медресе",
    "базар", "дүкен", "нан", "шай", "ас",
]

# 7. Неологизмы и сленг (ожидаем unknown)
NEOLOGISMS = [
    "гугл", "инстаграм", "тикток", "ютуб", "телеграм",
    "гаджет", "смартфон", "планшет", "ноутбук", "блютуз",
    "ковид", "коронавирус", "вакцина", "карантин", "локдаун",
    "селфи", "хештег", "лайк", "репост", "сторис",
    "криптовалюта", "биткоин", "блокчейн", "майнинг", "токен",
]

# 8. Опечатки (намеренные ошибки)
TYPOS = [
    "мектеб", "китап", "окушы", "мугалім", "уныверситет",
    "балалар", "жаксы", "улкен", "кисі", "ески",
    "баладым", "келдім", "жаздым", "окыдым", "айттым",
    "Казакстан", "Алматы", "Астана", "Шымкент", "Караганды",
]

# 9. Регистр (заглавные буквы)
CASE_VARIATIONS = [
    "Мен", "Сен", "Ол", "Біз", "Сіз", "Олар",
    "ҚАЗАҚСТАН", "АЛМАТЫ", "АСТАНА", "МЕКТЕП", "УНИВЕРСИТЕТ",
    "МеКтЕп", "КіТаП", "БаЛа", "АнА", "ӘкЕ",
]

# 10. Составные слова
COMPOUND_WORDS = [
    "ата-ана", "ата-баба", "ағайын-туыс", "ер-азамат", "қыз-келіншек",
    "қара-торы", "ақ-қара", "үлкен-кіші", "жақсы-жаман", "жаңа-ескі",
    "оқу-жазу", "тыңдау-түсіну", "сөйлеу-оқу", "көру-есту", "сезу-түсіну",
]

# 11. Редкие/архаичные слова
RARE_WORDS = [
    "ақсақал", "батыр", "би", "болыс", "сұлтан", "хан",
    "жасақ", "қосын", "әскер", "жауынгер", "батыр", "қаһарман",
    "әулие", "пір", "имам", "молда", "қожа", "сейіт",
]

# 12. Омонимы (многозначные)
HOMONYMS = [
    "бар", "жат", "қой", "ал", "бас", "көз", "қол", "аяқ", "ат", "жол",
    "тіл", "сөз", "ой", "жан", "дүние", "әлем", "өмір", "уақыт", "күн", "түн",
]

# 13. Числительные и даты
NUMERALS = [
    "бір", "екі", "үш", "төрт", "бес", "алты", "жеті", "сегіз", "тоғыз", "он",
    "жиырма", "отыз", "қырық", "елу", "алпыс", "жетпіс", "сексен", "тоқсан", "жүз", "мың",
    "бірінші", "екінші", "үшінші", "төртінші", "бесінші",
    "біреу", "екеу", "үшеу", "төртеу", "бесеу",
]

# 14. Служебные слова
FUNCTION_WORDS = [
    "және", "бірақ", "немесе", "себебі", "өйткені", "сондықтан",
    "үшін", "арқылы", "туралы", "жайында", "бойынша", "қарай",
    "да", "де", "та", "те", "ма", "ме", "ба", "бе", "па", "пе",
]

def analyze_word(word: str) -> Dict[str, Any]:
    """Анализирует одно слово через API"""
    try:
        resp = requests.get(f"{API_URL}/analyze", params={"word": word}, timeout=5)
        data = resp.json()
        return {
            "word": word,
            "is_unknown": data.get("is_unknown", True),
            "candidates_count": data.get("candidates_count", 0),
            "analyses": data.get("analyses", []),
            "primary_lemma": data["analyses"][0]["lemma"] if data.get("analyses") else None,
            "primary_tags": data["analyses"][0]["tags"] if data.get("analyses") else [],
            "error": None
        }
    except Exception as e:
        return {
            "word": word,
            "is_unknown": True,
            "candidates_count": 0,
            "analyses": [],
            "primary_lemma": None,
            "primary_tags": [],
            "error": str(e)
        }

def run_tests() -> pd.DataFrame:
    """Запускает тесты по всем категориям"""
    
    all_tests = [
        ("Простые слова", SIMPLE_WORDS),
        ("Сложная морфология", COMPLEX_MORPHOLOGY),
        ("Глагольные формы", VERB_FORMS),
        ("Причастия/деепричастия", PARTICIPLES),
        ("Собственные имена", PROPER_NOUNS),
        ("Заимствования", LOANWORDS),
        ("Неологизмы/сленг", NEOLOGISMS),
        ("Опечатки", TYPOS),
        ("Регистр", CASE_VARIATIONS),
        ("Составные слова", COMPOUND_WORDS),
        ("Редкие слова", RARE_WORDS),
        ("Омонимы", HOMONYMS),
        ("Числительные", NUMERALS),
        ("Служебные слова", FUNCTION_WORDS),
    ]
    
    results = []
    total_words = sum(len(words) for _, words in all_tests)
    processed = 0
    
    print(f"Тестируем {total_words} слов...\n")
    
    for category, words in all_tests:
        print(f"📂 {category} ({len(words)} слов)...")
        
        for word in words:
            result = analyze_word(word)
            result["category"] = category
            results.append(result)
            processed += 1
            
        # Статистика по категории
        cat_results = [r for r in results if r["category"] == category]
        recognized = sum(1 for r in cat_results if not r["is_unknown"])
        print(f"   ✓ Распознано: {recognized}/{len(words)} ({100*recognized/len(words):.0f}%)")
    
    # Создаём DataFrame
    df = pd.DataFrame(results)
    
    # Добавляем колонки для анализа
    df["status"] = df["is_unknown"].apply(lambda x: "❌ Unknown" if x else "✅ OK")
    df["tags_str"] = df["primary_tags"].apply(lambda x: ", ".join(x) if x else "")
    df["full_analysis"] = df.apply(
        lambda r: r["analyses"][0]["full_analysis"] if r["analyses"] else "", axis=1
    )
    
    return df

def generate_excel(df: pd.DataFrame, output_path: str):
    """Генерирует Excel файл с результатами"""
    
    # Выбираем нужные колонки
    export_df = df[[
        "category", "word", "status", "primary_lemma", 
        "tags_str", "candidates_count", "full_analysis"
    ]].copy()
    
    export_df.columns = [
        "Категория", "Слово", "Статус", "Лемма",
        "Теги", "Кол-во разборов", "Полный анализ"
    ]
    
    # Сохраняем в Excel
    with pd.ExcelWriter(output_path, engine='openpyxl') as writer:
        # Основной лист с результатами
        export_df.to_excel(writer, sheet_name="Результаты", index=False)
        
        # Сводка по категориям
        summary = df.groupby("category").agg({
            "word": "count",
            "is_unknown": lambda x: (~x).sum(),
        }).reset_index()
        summary.columns = ["Категория", "Всего слов", "Распознано"]
        summary["% распознано"] = (100 * summary["Распознано"] / summary["Всего слов"]).round(1)
        summary["Не распознано"] = summary["Всего слов"] - summary["Распознано"]
        
        summary.to_excel(writer, sheet_name="Сводка", index=False)
        
        # Только ошибки
        errors_df = export_df[export_df["Статус"] == "❌ Unknown"]
        errors_df.to_excel(writer, sheet_name="Ошибки", index=False)
        
        # Омонимия (>3 разборов)
        ambiguous_df = export_df[export_df["Кол-во разборов"] > 3]
        ambiguous_df.to_excel(writer, sheet_name="Омонимия", index=False)
    
    print(f"\n📊 Excel сохранён: {output_path}")

def print_summary(df: pd.DataFrame):
    """Выводит сводную статистику"""
    
    total = len(df)
    recognized = (~df["is_unknown"]).sum()
    unknown = df["is_unknown"].sum()
    
    print("\n" + "="*60)
    print("📊 ИТОГОВАЯ СТАТИСТИКА")
    print("="*60)
    print(f"Всего слов:        {total}")
    print(f"Распознано:        {recognized} ({100*recognized/total:.1f}%)")
    print(f"Не распознано:     {unknown} ({100*unknown/total:.1f}%)")
    print()
    
    # По категориям
    print("По категориям:")
    print("-"*60)
    for category in df["category"].unique():
        cat_df = df[df["category"] == category]
        cat_total = len(cat_df)
        cat_ok = (~cat_df["is_unknown"]).sum()
        pct = 100 * cat_ok / cat_total
        bar = "█" * int(pct/5) + "░" * (20 - int(pct/5))
        print(f"{category:25} {bar} {cat_ok:3}/{cat_total:3} ({pct:5.1f}%)")
    
    # Топ проблемных слов
    print("\n" + "-"*60)
    print("❌ Примеры нераспознанных слов:")
    unknown_words = df[df["is_unknown"]]["word"].tolist()[:15]
    print(", ".join(unknown_words))
    
    # Топ омонимичных
    print("\n🔄 Топ омонимичных слов (много разборов):")
    top_ambiguous = df.nlargest(5, "candidates_count")[["word", "candidates_count"]]
    for _, row in top_ambiguous.iterrows():
        print(f"  {row['word']}: {row['candidates_count']} вариантов")

if __name__ == "__main__":
    # Проверяем доступность API
    try:
        resp = requests.get(f"{API_URL}/health", timeout=2)
        if resp.status_code != 200:
            raise Exception("API не отвечает")
    except:
        print("❌ API недоступен! Запустите: ./run_api.sh")
        exit(1)
    
    print("🚀 Стресс-тест казахского FST-анализатора")
    print("="*60)
    
    # Запускаем тесты
    start_time = time.time()
    df = run_tests()
    elapsed = time.time() - start_time
    
    print(f"\n⏱️  Время выполнения: {elapsed:.2f} сек")
    
    # Выводим сводку
    print_summary(df)
    
    # Сохраняем в Excel
    output_path = "/home/oysyn/Date_Index/anti-plagiarism/lemma/apertium_kaz_fst/out/stress_test_results.xlsx"
    generate_excel(df, output_path)
    
    print("\n✅ Готово!")
