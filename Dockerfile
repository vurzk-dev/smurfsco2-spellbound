FROM python:3.9-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HOST=0.0.0.0 \
    PORT=8080 \
    SMURFS_DATA_DIR=/data

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py game_data.py l10n_data.py font_patch.py index.html login.html ./
COPY villages ./villages

RUN useradd --create-home --shell /bin/bash appuser \
    && mkdir -p /data /app/Spellbound /app/sspp \
    && chown -R appuser:appuser /data /app

USER appuser

EXPOSE 8080

CMD ["python", "app.py"]
