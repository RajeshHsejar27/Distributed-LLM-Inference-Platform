FROM python:3.10-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY workers/ workers/
COPY common/ common/

ENV MODEL_NAME=orca-mini-3b.gguf

EXPOSE 8001

CMD ["uvicorn", "workers.worker:app", "--host", "0.0.0.0", "--port", "8001"]
