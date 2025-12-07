# Скрипт для создания виртуального окружения и запуска проекта
# PowerShell

Write-Host "=== Настройка проекта для локального запуска ===" -ForegroundColor Green

# Проверка Python
Write-Host "`nПроверка Python..." -ForegroundColor Yellow
$pythonCmd = $null

# Пробуем разные варианты
if (Get-Command python -ErrorAction SilentlyContinue) {
    $test = python --version 2>&1
    if ($test -match "Python \d+") {
        $pythonCmd = "python"
        Write-Host "Найден: $test" -ForegroundColor Green
    }
}

if (-not $pythonCmd -and (Get-Command py -ErrorAction SilentlyContinue)) {
    $test = py --version 2>&1
    if ($test -match "Python \d+") {
        $pythonCmd = "py"
        Write-Host "Найден через py launcher: $test" -ForegroundColor Green
    }
}

if (-not $pythonCmd) {
    Write-Host "Ошибка: Python не найден. Установите Python 3.14+ и добавьте в PATH" -ForegroundColor Red
    exit 1
}

# Создание виртуального окружения
Write-Host "`nСоздание виртуального окружения..." -ForegroundColor Yellow
if (Test-Path "venv") {
    Write-Host "Виртуальное окружение уже существует" -ForegroundColor Yellow
    $recreate = Read-Host "Пересоздать? (y/n)"
    if ($recreate -eq "y" -or $recreate -eq "Y") {
        Write-Host "Удаление старого окружения..." -ForegroundColor Yellow
        Remove-Item -Recurse -Force venv -ErrorAction SilentlyContinue
        Start-Sleep -Seconds 1
    } else {
        Write-Host "Используем существующее окружение" -ForegroundColor Green
    }
}

if (-not (Test-Path "venv")) {
    Write-Host "Создание нового виртуального окружения..." -ForegroundColor Yellow
    & $pythonCmd -m venv venv
    if ($LASTEXITCODE -ne 0) {
        Write-Host "Ошибка при создании виртуального окружения" -ForegroundColor Red
        exit 1
    }
    
    # Проверяем, что venv создался
    if (-not (Test-Path "venv")) {
        Write-Host "Ошибка: папка venv не создана" -ForegroundColor Red
        exit 1
    }
    
    Write-Host "Виртуальное окружение создано" -ForegroundColor Green
    
    # Ждем завершения создания файлов
    Write-Host "Ожидание завершения создания..." -ForegroundColor Gray
    Start-Sleep -Seconds 3
}

# Определение пути к Python в venv
$venvPython = "venv\Scripts\python.exe"
if (-not (Test-Path $venvPython)) {
    Write-Host "Ошибка: Python в venv не найден по пути: $venvPython" -ForegroundColor Red
    Write-Host "Проверка альтернативных путей..." -ForegroundColor Yellow
    
    # Проверяем альтернативные пути
    $altPaths = @(
        "venv\bin\python.exe",
        "venv\python.exe",
        (Get-ChildItem -Path "venv" -Recurse -Filter "python.exe" -ErrorAction SilentlyContinue | Select-Object -First 1).FullName
    )
    
    $found = $false
    foreach ($path in $altPaths) {
        if ($path -and (Test-Path $path)) {
            $venvPython = $path
            Write-Host "Найден Python по пути: $venvPython" -ForegroundColor Green
            $found = $true
            break
        }
    }
    
    if (-not $found) {
        Write-Host "Python не найден в venv. Содержимое venv:" -ForegroundColor Red
        Get-ChildItem venv -Recurse -Directory | Select-Object FullName | Format-Table
        exit 1
    }
}

# Обновление pip
Write-Host "`nОбновление pip..." -ForegroundColor Yellow
& $venvPython -m pip install --upgrade pip
if ($LASTEXITCODE -ne 0) {
    Write-Host "Ошибка при обновлении pip" -ForegroundColor Red
    exit 1
}

# Установка зависимостей
Write-Host "`nУстановка зависимостей из requirements.txt..." -ForegroundColor Yellow
& $venvPython -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) {
    Write-Host "Ошибка при установке зависимостей" -ForegroundColor Red
    exit 1
}

# Установка браузеров Playwright
Write-Host "`nУстановка браузеров Playwright..." -ForegroundColor Yellow
& $venvPython -m playwright install chromium
if ($LASTEXITCODE -ne 0) {
    Write-Host "Ошибка при установке браузеров" -ForegroundColor Red
    exit 1
}

# Создание необходимых папок
Write-Host "`nСоздание необходимых папок..." -ForegroundColor Yellow
$folders = @("storage", "logs", "data\results\avatars")
foreach ($folder in $folders) {
    if (-not (Test-Path $folder)) {
        New-Item -ItemType Directory -Path $folder -Force | Out-Null
        Write-Host "  Создана папка: $folder" -ForegroundColor Gray
    }
}

# Проверка файла с номерами
Write-Host "`nПроверка файла с номерами..." -ForegroundColor Yellow
if (-not (Test-Path "data\numbers.txt") -or (Get-Content "data\numbers.txt" | Where-Object { $_ -notmatch "^#" -and $_.Trim() -ne "" }).Count -eq 0) {
    Write-Host "  ВНИМАНИЕ: Файл data\numbers.txt пуст или не содержит номеров!" -ForegroundColor Red
    Write-Host "  Добавьте номера в data\numbers.txt перед запуском" -ForegroundColor Yellow
}

# Запуск
Write-Host "`n=== Запуск проекта ===" -ForegroundColor Green
Write-Host "Браузер откроется в видимом режиме для авторизации" -ForegroundColor Yellow
Write-Host "Для остановки нажмите Ctrl+C`n" -ForegroundColor Gray

& $venvPython src\main.py

Write-Host "`n=== Завершено ===" -ForegroundColor Green

