FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt || true
COPY backend ./backend
COPY frontend ./frontend
RUN mkdir -p /data && useradd --create-home --uid 10001 policyguard && chown -R policyguard:policyguard /app /data
# 컨테이너 포트 퍼블리시를 위해 비루프백 바인딩을 명시적으로 허용합니다. 호스트 노출은 신뢰된 네트워크로 제한하십시오.
ENV POLICYGUARD_HOST=0.0.0.0 POLICYGUARD_PORT=8798 POLICYGUARD_DB=/data/policyguard.db POLICYGUARD_ALLOW_REMOTE=1
VOLUME ["/data"]
EXPOSE 8798
USER policyguard
CMD ["python", "backend/server.py"]
