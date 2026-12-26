FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY birdid ./birdid
COPY web ./web

EXPOSE 8000

# 监听 $PORT（Railway 等平台会注入端口；本地/无注入时回退 8000），
# 并信任反代的 X-Forwarded-For，让按 IP 限流读到真实客户端地址。
CMD ["sh", "-c", "uvicorn birdid.api.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips='*'"]
