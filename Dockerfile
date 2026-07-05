FROM python:3.12-slim

WORKDIR /app

# 系统依赖：gcc 编译用，libpq-dev 给 asyncpg
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc libpq-dev && rm -rf /var/lib/apt/lists/*

# 先装依赖（利用 Docker 层缓存：代码变了不重装依赖）
COPY pyproject.toml README.md ./
COPY app ./app
RUN pip install --no-cache-dir -e ".[dev]"

EXPOSE 8000

# 开发模式：热重载。volume 挂载代码后，改文件自动重载
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]
