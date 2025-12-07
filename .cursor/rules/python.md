---
description: Правила для Python 3.14 - стиль кода, type hints, обработка ошибок
globs: ["**/*.py"]
alwaysApply: true
---

# Python правила

## Версия и стиль

- Python 3.14.0
- PEP 8 стиль
- Максимальная длина строки: 100 символов
- Используй `black` форматирование

## Type hints

```python
def check_number(phone: str, messenger: str) -> dict[str, Any]:
    """Проверяет номер в мессенджере."""
    pass
```

## Импорты

- Стандартная библиотека
- Сторонние библиотеки
- Локальные модули
- Каждая группа через пустую строку

```python
import json
import logging
from pathlib import Path
from typing import Any, Optional

from playwright.sync_api import sync_playwright, Browser, Page

from src.utils import save_avatar
```

## Обработка ошибок

```python
import logging

logger = logging.getLogger(__name__)

try:
    result = risky_operation()
except SpecificError as e:
    logger.error(f"Ошибка при выполнении: {e}", exc_info=True)
    raise
except Exception as e:
    logger.critical(f"Неожиданная ошибка: {e}", exc_info=True)
    raise
```

## Логирование

```python
import logging

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('logs/app.log'),
        logging.StreamHandler()
    ]
)
```

## Пути

```python
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent.parent
DATA_DIR = PROJECT_ROOT / "data"
RESULTS_DIR = DATA_DIR / "results"
AVATARS_DIR = RESULTS_DIR / "avatars"
```
