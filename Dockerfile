FROM python:3.11-slim

WORKDIR /app
COPY . /app
RUN pip install --no-cache-dir fastapi>=0.110.0 uvicorn>=0.27.0 pydantic>=2.0.0 && \
    mkdir -p /tmp/edgetrafficsim-data && chmod -R a+rwX /app /tmp/edgetrafficsim-data

ENV PYTHONUNBUFFERED=1 \
    PYTHONIOENCODING=utf-8 \
    EDGETRAFFICSIM_DEMO=1 \
    EDGETRAFFICSIM_HOST=0.0.0.0 \
    EDGETRAFFICSIM_DATA_DIR=/tmp/edgetrafficsim-data \
    PORT=7860

EXPOSE 7860

CMD ["sh", "-c", "python -X utf8 edgetrafficsim.py web --demo --host 0.0.0.0 --port ${PORT:-7860}"]
