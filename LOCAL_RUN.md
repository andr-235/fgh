# Локальный запуск (без Docker)

## Требования

- Python 3.14.0 (или 3.11+)
- PowerShell (для Windows)

## Быстрый старт (Windows PowerShell)

### Первый запуск:

1. **Откройте PowerShell в папке проекта**

2. **Запустите скрипт установки:**
```powershell
.\setup_and_run.ps1
```

Скрипт автоматически:
- Создаст виртуальное окружение `venv`
- Установит все зависимости
- Установит браузеры Playwright
- Создаст необходимые папки
- Запустит проект

3. **При первом запуске:**
   - Выберите режим (headless или видимый браузер)
   - Откроется браузер Chrome/Chromium (если не headless)
   - Отсканируйте QR-код для WhatsApp Web
   - Войдите в Max (если нужно)
   - Сессии сохранятся в `storage/`

### Последующие запуски:

```powershell
.\run.ps1
```

Или вручную:
```powershell
.\venv\Scripts\Activate.ps1
$env:HEADLESS="false"  # или "true" для фонового режима
python src\main.py
```

## Ручная установка (Linux/Mac)

1. **Создайте виртуальное окружение:**
```bash
python -m venv venv
source venv/bin/activate
```

2. **Установите зависимости:**
```bash
pip install -r requirements.txt
playwright install chromium
```

3. **Запустите:**
```bash
HEADLESS=false python src/main.py
```

## Структура

Проект создаст папки автоматически:
- `storage/` - сессии браузеров
- `logs/` - логи
- `data/results/` - результаты

## Отладка

Логи выводятся в консоль и сохраняются в `logs/app.log`

