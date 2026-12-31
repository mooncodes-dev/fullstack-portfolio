# ChurnGuard v1.0.0 — Python 3.10+ 표준 라이브러리만 사용(외부 pip 없음)
FROM python:3.12-slim
WORKDIR /app
COPY . /app
ENV CHURNGUARD_HOST=127.0.0.1 CHURNGUARD_PORT=8797 CHURNGUARD_DB=/data/churnguard.db PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
VOLUME ["/data"]
EXPOSE 8797
# 서버는 루프백에만 바인딩한다. 호스트에서 접근하려면 다음처럼 실행한다:
# docker run --rm --network host -v churnguard-data:/data churnguard
CMD ["python3", "backend/server.py", "--host", "127.0.0.1", "--port", "8797", "--db", "/data/churnguard.db"]
