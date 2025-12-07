#!/bin/bash
# Локальный запуск для Linux/Mac

echo "Установка зависимостей..."
pip install -r requirements.txt

echo "Установка браузеров Playwright..."
playwright install chromium

echo "Запуск с видимым браузером..."
export HEADLESS=false
python src/main.py


