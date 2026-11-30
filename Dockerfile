FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY birdid ./birdid
COPY web ./web

EXPOSE 8000

CMD ["uvicorn", "birdid.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
