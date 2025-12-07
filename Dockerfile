FROM mcr.microsoft.com/playwright/python:v1.40.0

WORKDIR /app

# Установка Xvfb и VNC для графического интерфейса
RUN DEBIAN_FRONTEND=noninteractive TZ=UTC apt-get update && \
    DEBIAN_FRONTEND=noninteractive TZ=UTC apt-get install -y \
    xvfb \
    x11vnc \
    fluxbox \
    x11-utils \
    tzdata \
    && ln -snf /usr/share/zoneinfo/UTC /etc/localtime && echo UTC > /etc/timezone \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Установка браузеров (если не включены в образ)
RUN playwright install chromium --with-deps

ENV PYTHONPATH=/app/src
ENV DISPLAY=:99

# Скрипт для запуска Xvfb и VNC
COPY docker-entrypoint.sh /docker-entrypoint.sh
RUN chmod +x /docker-entrypoint.sh

ENTRYPOINT ["/docker-entrypoint.sh"]
CMD ["python", "src/main.py"]

