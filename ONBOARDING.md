# Онбординг нового разработчика

## Обзор проекта

MaxCheck — автоматическая проверка номеров телефонов в WhatsApp Web и Max через браузерную автоматизацию.

**Технологии:**
- Python 3.14.0 (или 3.11+)
- Playwright для автоматизации браузера
- Docker для изоляции окружения
- VNC для доступа к браузеру в Docker

## 1. Настройка окружения

### 1.1 Установка базовых инструментов

**Linux/Mac:**
```bash
# Python 3.11+ (проверка версии)
python3 --version

# Git
git --version

# Docker и Docker Compose
docker --version
docker-compose --version
```

**Windows:**
- Python 3.11+ с [python.org](https://www.python.org/downloads/)
- Git for Windows
- Docker Desktop
- PowerShell 5.1+

### 1.2 Настройка Git

```bash
git config --global user.name "Ваше Имя"
git config --global user.email "your.email@example.com"

# Проверка SSH ключа (если используется SSH)
ssh -T git@github.com
```

### 1.3 Клонирование репозитория

```bash
git clone <repository-url>
cd MaxCheck
```

## 2. Настройка среды разработки

### 2.1 Локальная установка (без Docker)

**Windows (PowerShell):**
```powershell
.\setup_and_run.ps1
```

**Linux/Mac:**
```bash
python3 -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
playwright install chromium --with-deps
```

**Fedora (если `--with-deps` не работает):**
```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
# Установка зависимостей Chromium вручную
sudo dnf install -y nss atk at-spi2-atk cups-libs libdrm libxkbcommon libxshmfence libXcomposite libXdamage libXfixes libXrandr mesa-libgbm alsa-lib
playwright install chromium
```
*Примечание: Playwright может показать предупреждение о неофициальной поддержке Fedora и использовать fallback build для Ubuntu. Это нормально и не влияет на работу.*

### 2.2 Настройка IDE

**Рекомендуемые расширения для VS Code:**
- Python
- Pylance
- Python Test Explorer
- Docker
- GitLens

**Настройка Python интерпретатора:**
- Выберите интерпретатор из `venv` (Ctrl+Shift+P → "Python: Select Interpreter")

### 2.3 Структура проекта

```
MaxCheck/
├── src/
│   ├── main.py              # Главный скрипт
│   ├── max_messenger.py     # Модуль Max
│   ├── utils.py             # Утилиты
│   └── whatsapp/            # Модуль WhatsApp
│       ├── whatsapp_checker.py
│       ├── authentication.py
│       ├── browser_manager.py
│       └── ...
├── tests/                   # Тесты
├── data/                    # Данные (создается автоматически)
│   ├── numbers.txt          # Входные номера
│   └── results/             # Результаты
├── storage/                 # Сессии браузеров
├── logs/                    # Логи
├── docker-compose.yml       # Docker конфигурация
└── requirements.txt         # Python зависимости
```

## 3. Первый запуск

### 3.1 Подготовка данных

Создайте файл с номерами:
```bash
mkdir -p data
echo "+79991234567" > data/numbers.txt
```

Формат номеров:
- `+79991234567`
- `79991234567`
- `89991234567`

### 3.2 Запуск через Docker (рекомендуется)

```bash
docker-compose up --build
```

**Первый запуск:**
1. Подключитесь через VNC: `localhost:5900`
2. Отсканируйте QR-код для WhatsApp Web
3. Войдите в Max (если нужно)
4. Сессии сохранятся в `storage/`

**Последующие запуски:**
- Сессии загрузятся автоматически
- Можно использовать `HEADLESS=true` для фонового режима

### 3.3 Локальный запуск

**Windows:**
```powershell
.\run.ps1
```

**Linux/Mac:**
```bash
source venv/bin/activate
HEADLESS=false python src/main.py
```

## 4. Проверка работоспособности

### 4.1 Запуск тестов

```bash
# Активируйте виртуальное окружение
source venv/bin/activate  # или venv\Scripts\activate на Windows

# Запуск тестов
pytest tests/

# С покрытием
pytest tests/ --cov=src
```

### 4.2 Проверка результатов

После запуска проверьте:
- `data/results/results.json` — JSON с результатами
- `data/results/avatars/` — аватарки контактов
- `logs/app.log` — логи приложения

### 4.3 Проверка Docker

```bash
# Проверка контейнера
docker-compose ps

# Просмотр логов
docker-compose logs -f

# Остановка
docker-compose down
```

## 5. Знакомство с кодом

### 5.1 Точки входа

**Главный скрипт:** `src/main.py`
- Координация проверки номеров
- Управление сессиями WhatsApp и Max
- Сохранение результатов

**Модули:**
- `src/whatsapp/whatsapp_checker.py` — логика проверки WhatsApp
- `src/max_messenger.py` — логика проверки Max
- `src/utils.py` — утилиты для работы с данными

### 5.2 Ключевые компоненты

**WhatsApp модуль:**
- `authentication.py` — авторизация
- `browser_manager.py` — управление браузером
- `contact_searcher.py` — поиск контактов
- `contact_info.py` — получение информации о контакте

**Утилиты:**
- `normalize_phone()` — нормализация номеров
- `load_results()` / `save_results()` — работа с результатами
- `save_avatar()` — сохранение аватарок

### 5.3 Переменные окружения

- `HEADLESS` — запуск в headless режиме (по умолчанию: `true`)
- `FORCE_RECHECK` — принудительная повторная проверка всех номеров

## 6. Разработка

### 6.1 Создание тестов

Тесты находятся в `tests/`:
- `test_whatsapp.py` — тесты WhatsApp модуля
- `conftest.py` — фикстуры pytest

**Пример запуска:**
```bash
pytest tests/test_whatsapp.py -v
```

### 6.2 Логирование

Логи настраиваются в `src/main.py`:
- Уровень: `DEBUG` (для разработки)
- Файл: `logs/app.log`
- Консоль: вывод в реальном времени

### 6.3 Отладка

**Локальная отладка:**
```bash
HEADLESS=false python src/main.py
```

**Docker отладка:**
```bash
# Подключение к контейнеру
docker-compose exec browser-automation /bin/bash

# Просмотр логов
docker-compose logs -f browser-automation
```

## 7. Чек-лист онбординга

- [ ] Python 3.11+ установлен
- [ ] Git настроен (имя, email, SSH ключ)
- [ ] Репозиторий склонирован
- [ ] Виртуальное окружение создано
- [ ] Зависимости установлены (`pip install -r requirements.txt`)
- [ ] Playwright браузеры установлены (`playwright install chromium`)
- [ ] Тесты проходят (`pytest tests/`)
- [ ] Docker установлен и работает
- [ ] Приложение запускается локально
- [ ] Приложение запускается в Docker
- [ ] VNC подключение работает (для Docker)
- [ ] Авторизация в WhatsApp работает
- [ ] Авторизация в Max работает
- [ ] Результаты сохраняются корректно
- [ ] Изучена структура проекта
- [ ] Прочитана документация (README, QUICKSTART, LOCAL_RUN)
- [ ] Создан первый тест или внесено первое изменение
- [ ] Отправлен первый PR

## 8. Полезные ссылки

- [README.md](README.md) — общая информация о проекте
- [QUICKSTART.md](QUICKSTART.md) — быстрый старт
- [LOCAL_RUN.md](LOCAL_RUN.md) — локальный запуск
- [VNC_ACCESS.md](VNC_ACCESS.md) — доступ через VNC

## 9. Частые проблемы

### Проблема: Не находится файл `data/numbers.txt`
**Решение:** Убедитесь, что файл создан в корне проекта: `data/numbers.txt`

### Проблема: Ошибка при установке Playwright
**Решение:** 
- Ubuntu/Debian: `playwright install chromium --with-deps`
- Fedora: установите зависимости вручную:
```bash
sudo dnf install -y nss atk at-spi2-atk cups-libs libdrm libxkbcommon libxshmfence libXcomposite libXdamage libXfixes libXrandr mesa-libgbm alsa-lib
playwright install chromium
```
*Предупреждение о неофициальной поддержке Fedora - это нормально, Playwright использует совместимый билд.*

### Проблема: Не подключается VNC
**Решение:** 
- Проверьте, что контейнер запущен: `docker-compose ps`
- Используйте адрес `localhost:5900` или `localhost::5900` (двойное двоеточие)

### Проблема: Сессия не сохраняется
**Решение:** 
- Проверьте права на папку `storage/`
- Убедитесь, что папка существует и доступна для записи

## 10. Следующие шаги

После завершения онбординга:
1. Изучите код основных модулей
2. Запустите тесты и убедитесь, что все проходят
3. Попробуйте внести небольшое изменение (например, добавить логирование)
4. Создайте тест для нового функционала
5. Отправьте PR с изменениями

