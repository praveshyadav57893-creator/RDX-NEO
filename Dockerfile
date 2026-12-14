FROM python:3.11-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    unzip \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir flask flask-socketio psutil werkzeug eventlet gunicorn

COPY . .

RUN if [ -f nehost.zip ]; then unzip -o nehost.zip; fi

ENV PORT=3000
CMD ["python", "app.py"]
