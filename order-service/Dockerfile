FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt

# Python automatically imports sitecustomize.py at interpreter startup.
COPY sitecustomize.py /opt/otel_config/usercustomize.py

ENV PYTHONPATH="/opt/otel_config:${PYTHONPATH}"

COPY . .

EXPOSE 8000
CMD ["opentelemetry-instrument", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
