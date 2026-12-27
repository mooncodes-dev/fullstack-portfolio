# SiteLedger v1.0.0 — 표준 라이브러리만 쓰는 로컬 워크벤치 이미지
FROM python:3.12-slim

WORKDIR /app
COPY . /app

ENV SITELEDGER_HOST=127.0.0.1 \
    SITELEDGER_PORT=8795 \
    SITELEDGER_DB=/data/siteledger.db \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

VOLUME ["/data"]
EXPOSE 8795

# 서버는 루프백(127.0.0.1)에만 바인딩한다.
# 호스트에만 노출하려면: docker run --rm --network host -v siteledger-data:/data siteledger
CMD ["python3", "backend/server.py", "--host", "127.0.0.1", "--port", "8795", "--db", "/data/siteledger.db"]
