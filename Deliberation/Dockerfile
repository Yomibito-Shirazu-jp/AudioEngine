FROM python:3.12-slim

WORKDIR /app

COPY Deliberation/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY Deliberation/deliberation/ ./deliberation/
COPY shared/ ./shared/

RUN groupadd -r appuser && useradd -r -g appuser -d /app -s /sbin/nologin appuser \
    && chown -R appuser:appuser /app
USER appuser

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8080/health')" || exit 1

CMD ["python", "-m", "deliberation"]
