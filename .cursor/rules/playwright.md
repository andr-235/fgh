---
description: Правила для работы с Playwright - автоматизация браузера, сессии, таймауты
globs: ["**/*.py"]
alwaysApply: true
---

# Playwright правила

## Инициализация

```python
from playwright.sync_api import sync_playwright, Browser, BrowserContext, Page

with sync_playwright() as p:
    browser = p.chromium.launch(
        headless=True,
        args=['--no-sandbox', '--disable-setuid-sandbox']
    )
    context = browser.new_context(
        viewport={'width': 1920, 'height': 1080},
        user_agent='Mozilla/5.0...'
    )
    page = context.new_page()
```

## Сохранение сессий

```python
# Сохранение после авторизации
context.storage_state(path='storage/whatsapp_session.json')

# Загрузка при следующем запуске
context = browser.new_context(
    storage_state='storage/whatsapp_session.json'
)
```

## Ожидание элементов

```python
# Правильно
page.wait_for_selector('selector', timeout=10000)
page.wait_for_load_state('networkidle')

# Неправильно
import time
time.sleep(5)
```

## Поиск элементов

```python
# Используй locator API
element = page.locator('selector')
if element.is_visible():
    text = element.text_content()
    element.click()
```

## Скриншоты и изображения

```python
# Скриншот элемента
avatar = page.locator('.avatar')
avatar.screenshot(path='avatar.png')

# Скачивание изображения
async with page.expect_download() as download_info:
    page.click('a.download')
download = download_info.value
await download.save_as('avatar.jpg')
```

## Обработка ошибок

```python
try:
    page.goto(url, timeout=30000)
    page.wait_for_selector('.content', timeout=10000)
except TimeoutError:
    logger.warning(f"Таймаут при загрузке {url}")
    return None
except Exception as e:
    logger.error(f"Ошибка: {e}")
    raise
```

## Таймауты

- Навигация: 30000ms
- Селекторы: 10000ms
- Загрузка страницы: `networkidle` или `domcontentloaded`
