FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY pyproject.toml ./
ARG PIP_INDEX_URL=https://mirrors.aliyun.com/pypi/simple/
RUN pip install --no-cache-dir -i ${PIP_INDEX_URL} "fastapi>=0.115" "uvicorn[standard]>=0.30" "sqlalchemy>=2.0" "alembic>=1.13" \
    "psycopg[binary]>=3.2" "argon2-cffi>=23.1" "python-multipart>=0.0.9" "openpyxl>=3.1"
COPY alembic.ini ./
COPY alembic ./alembic
COPY app ./app
RUN useradd --create-home zt && mkdir -p /data && chown zt /data
USER zt
EXPOSE 8000
# 启动前自动升级数据库结构，再启动服务
CMD ["sh", "-c", "alembic upgrade head && python -m app.cli seed && uvicorn app.main:app --host 0.0.0.0 --port 8000"]
