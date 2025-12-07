# Быстрый запуск (без установки)
# Используйте этот скрипт после первого запуска setup_and_run.ps1

Write-Host "=== Быстрый запуск проекта ===" -ForegroundColor Green

# Проверка виртуального окружения
if (-not (Test-Path "venv")) {
    Write-Host "Ошибка: Виртуальное окружение не найдено!" -ForegroundColor Red
    Write-Host "Запустите сначала setup_and_run.ps1" -ForegroundColor Yellow
    exit 1
}

# Проверка виртуального окружения
$venvPython = "venv\Scripts\python.exe"
if (-not (Test-Path $venvPython)) {
    Write-Host "Ошибка: Виртуальное окружение не найдено!" -ForegroundColor Red
    Write-Host "Запустите сначала setup_and_run.ps1" -ForegroundColor Yellow
    exit 1
}

# Запуск
Write-Host "`nЗапуск проекта..." -ForegroundColor Green
& $venvPython src\main.py

