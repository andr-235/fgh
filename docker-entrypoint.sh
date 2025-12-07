#!/bin/bash
set -e

export DISPLAY=:99

# Запускаем Xvfb в фоне
echo "Запуск Xvfb на дисплее :99..."
Xvfb :99 -screen 0 1920x1080x24 -ac +extension GLX +render -noreset &
XVFB_PID=$!

# Ждем, пока Xvfb запустится
echo "Ожидание запуска Xvfb..."
for i in {1..30}; do
    if xdpyinfo -display :99 >/dev/null 2>&1; then
        echo "Xvfb запущен успешно"
        break
    fi
    if [ $i -eq 30 ]; then
        echo "Ошибка: Xvfb не запустился за 30 секунд"
        exit 1
    fi
    sleep 1
done

# Запускаем оконный менеджер
echo "Запуск оконного менеджера..."
fluxbox &
sleep 1

# Запускаем VNC сервер (если HEADLESS=false)
if [ "$HEADLESS" != "true" ]; then
    echo "Запуск VNC сервера на порту 5900..."
    x11vnc -display :99 -forever -shared -rfbport 5900 -nopw -xkb -noxrecord -noxfixes -noxdamage &
    VNC_PID=$!
    echo "VNC доступен на localhost:5900"
    echo "Используйте VNC клиент для подключения"
    sleep 2
fi

# Выполняем переданную команду
exec "$@"

