---
description: Правила для Docker - Dockerfile, docker-compose, оптимизация образов
globs: ["Dockerfile", "docker-compose.yml", "**/.dockerignore"]
alwaysApply: true
---

# Docker правила

## Dockerfile

```dockerfile
FROM mcr.microsoft.com/playwright/python:v1.40.0

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Установка браузеров (если не включены в образ)
RUN playwright install chromium --with-deps

CMD ["python", "src/main.py"]
```

## docker-compose.yml

```yaml
version: '3.8'

services:
  browser-automation:
    build: .
    volumes:
      - ./data:/app/data
      - ./storage:/app/storage
      - ./logs:/app/logs
    environment:
      - PLAYWRIGHT_BROWSERS_PATH=/ms-playwright
      - HEADLESS=true
    restart: unless-stopped
```

## Оптимизация

- Используй `.dockerignore`
- Многоступенчатая сборка для уменьшения размера
- Кэширование pip зависимостей
- Volumes только для данных, не для кода

## .dockerignore

```
__pycache__/
*.pyc
*.pyo
*.pyd
.Python
env/
venv/
.venv
*.log
.git/
.cursor/
data/results/
storage/
```
