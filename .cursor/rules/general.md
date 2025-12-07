---
description: Общие правила проекта - автоматизация проверки номеров в мессенджерах
alwaysApply: true
---

# Общие правила проекта

## Технологии

- Python 3.14.0
- Playwright для автоматизации браузера (не Selenium)
- Docker с официальным образом Playwright
- Сохранение сессий через `storage_state`

## Основные принципы

- Используй `playwright` для автоматизации браузера (не Selenium)
- Асинхронный код через `async/await` где возможно
- Обработка ошибок через try/except с логированием
- Используй `pathlib` для работы с путями
- Логирование через `logging` модуль
- Type hints обязательны для всех функций
- Комментарии только там, где необходимо
- Не дублируй код

## Playwright

- Используй `sync_playwright` для синхронного API
- Сохраняй сессии через `context.storage_state(path='...')`
- Загружай сессии через `browser.new_context(storage_state='...')`
- Используй `page.wait_for_selector()` вместо `time.sleep()`
- Headless режим по умолчанию: `headless=True`
- Таймауты: навигация 30s, селекторы 10s

## Docker

- Базовый образ: `mcr.microsoft.com/playwright/python:v1.40.0`
- Или `python:3.14-slim` + установка Playwright
- Устанавливай браузеры: `playwright install chromium --with-deps`
- Volumes для: `data/`, `storage/`, `results/`
- Environment: `PLAYWRIGHT_BROWSERS_PATH=/ms-playwright`

## Обработка данных

- Номера в формате: `+79991234567` или `79991234567`
- Результаты в JSON: `{phone: {name, avatar_path, found_in: []}}`
- Аватарки сохраняй в `data/results/avatars/{phone}.jpg`
- Логи в `logs/` с ротацией

## Ошибки и таймауты

- Retry для сетевых ошибок: 3 попытки с экспоненциальной задержкой
- Таймаут поиска контакта: 10 секунд
- Таймаут загрузки страницы: 30 секунд
- Логируй все ошибки с контекстом

