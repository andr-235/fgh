@echo off
REM Локальный запуск для Windows

echo Установка зависимостей...
pip install -r requirements.txt

echo Установка браузеров Playwright...
playwright install chromium

echo Запуск с видимым браузером...
set HEADLESS=false
python src/main.py

pause


