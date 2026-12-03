FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --system worker
COPY app.py .
USER worker
CMD ["uvicorn", "app:app", "--host", "0.0.0.0"]
