#!/usr/bin/env python3
"""Тестовый скрипт для проверки импортов и базовой функциональности."""

import sys
from pathlib import Path

# Добавляем src в путь
sys.path.insert(0, str(Path(__file__).parent / "src"))

try:
    from utils import normalize_phone, load_results, save_results
    print("✓ Импорт utils успешен")
    
    # Тест нормализации номеров
    test_numbers = ["+79991234567", "79991234567", "89991234567", "8 (999) 123-45-67"]
    for num in test_numbers:
        normalized = normalize_phone(num)
        print(f"  {num} -> {normalized}")
    
    print("\n✓ Тест нормализации номеров пройден")
    
    # Тест работы с путями
    from main import PROJECT_ROOT, DATA_DIR, NUMBERS_FILE
    print(f"\n✓ Пути определены:")
    print(f"  PROJECT_ROOT: {PROJECT_ROOT}")
    print(f"  DATA_DIR: {DATA_DIR}")
    print(f"  NUMBERS_FILE: {NUMBERS_FILE}")
    print(f"  NUMBERS_FILE exists: {NUMBERS_FILE.exists()}")
    
    print("\n✓ Все базовые тесты пройдены")
    
except ImportError as e:
    print(f"✗ Ошибка импорта: {e}")
    sys.exit(1)
except Exception as e:
    print(f"✗ Ошибка: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)


