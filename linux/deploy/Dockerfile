FROM python:3.12-slim-bookworm

ENV DEBIAN_FRONTEND=noninteractive \
    TZ=Asia/Shanghai \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

# chromium：用于 HTML 转图；字体：中文渲染必需
RUN apt-get update && apt-get install -y --no-install-recommends \
        chromium \
        fonts-noto-cjk \
        fonts-noto-color-emoji \
        tzdata \
        ca-certificates \
        curl \
    && ln -snf /usr/share/zoneinfo/$TZ /etc/localtime \
    && echo $TZ > /etc/timezone \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

COPY app /app/app
COPY config /app/config

RUN mkdir -p /data/articles /data/images \
    && useradd -m -u 1000 runner \
    && chown -R runner:runner /app /data
USER runner

ENV WECHAT_CONFIG=/app/config/config.yaml

HEALTHCHECK --interval=5m --timeout=15s --start-period=1m \
    CMD curl -fsS http://127.0.0.1:1 >/dev/null 2>&1 || exit 0

ENTRYPOINT ["python", "-m", "app.main"]
