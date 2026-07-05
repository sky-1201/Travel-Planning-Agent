# 智能旅行规划一站式平台

基于多 Agent 协作 + OR-Tools 约束求解 + 动态重排的企业级智能旅行规划系统。MVP 聚焦厦门。

## 核心能力（两个护城河）

1. **约束求解引擎**：用 OR-Tools CP-SAT 排出满足多重约束（景点开放/闭馆/预约 + 地理距离 + 时间窗 + 体力 + 预算）的物理可行行程。LLM 只负责理解/筛选/解释，不负责排程。
2. **动态重排**：旅途变化（天气/闭馆/延误）时全链路自动重排，行程版本化留痕。

## 技术栈

| 类别 | 选型 |
|---|---|
| 后端 | FastAPI + SQLAlchemy 2.0 async + Alembic |
| Agent | LangGraph + LangChain |
| 约束求解 | OR-Tools CP-SAT（护城河1 核心） |
| 数据库 | PostgreSQL 16 + Redis 7 + ChromaDB |
| LLM | 通义千问 Qwen |
| 工具协议 | FastMCP |
| 异步任务 | Celery |
| 可观测 | LangSmith + Loguru |
| 部署 | Docker Compose + GitHub Actions |

## 快速开始

```bash
# 1. 启动基础设施（PostgreSQL + Redis + ChromaDB）
docker compose -f deploy/docker-compose.yml up -d

# 2. 安装依赖
pip install -e ".[dev]"

# 3. 配置环境变量
cp .env.example .env      # 然后编辑 .env 填入 API Key

# 4. 数据库迁移
alembic revision --autogenerate -m "init schema"
alembic upgrade head

# 5. 厦门景点入库
python scripts/seed_attractions.py

# 6. 启动服务
uvicorn app.main:app --reload
```

## 服务访问

所有服务通过 Docker Compose 启动。

### 访问地址

| 服务 | 地址 | 登录信息 |
|---|---|---|
| 后端 API 文档（Swagger） | http://localhost:8000/docs | 无需认证 |
| 后端根路径 | http://localhost:8000/ | - |
| 健康检查 | http://localhost:8000/api/v1/health | - |
| 就绪检查 | http://localhost:8000/api/v1/ready | - |
| pgAdmin（数据库可视化） | http://localhost:5050 | admin@travel.com / admin |
| ChromaDB（向量库） | http://localhost:8001 | - |

### 数据库连接

| 字段 | 值 |
|---|---|
| Host | `localhost`（宿主机访问）/ `postgres`（容器内） |
| Port | 5432 |
| Database | travel |
| Username | postgres |
| Password | postgres |

### pgAdmin 首次添加服务器

登录 pgAdmin → Add New Server：
- **General** 标签：Name 填 `travel-local`
- **Connection** 标签：Host=`postgres`、Port=5432、Database=travel、Username=postgres、Password=postgres

> Host 必须填 `postgres`（Docker 服务名），不是 localhost——pgAdmin 在容器网络内，用服务名连 postgres。

### 常用命令

```bash
# 启动所有服务
docker compose -f deploy/docker-compose.yml up -d

# 首次或改了 pyproject.toml 后，重建 app 镜像
docker compose -f deploy/docker-compose.yml up -d --build

# 看后端日志（实时，含热重载）
docker compose -f deploy/docker-compose.yml logs -f app

# 进后端容器执行命令（迁移/seed/测试都在容器内跑）
docker compose -f deploy/docker-compose.yml exec app alembic upgrade head
docker compose -f deploy/docker-compose.yml exec app python scripts/seed_attractions.py
docker compose -f deploy/docker-compose.yml exec app pytest

# 停止所有服务（数据保留）
docker compose -f deploy/docker-compose.yml down

# 停止并删除数据（慎用）
docker compose -f deploy/docker-compose.yml down -v
```

## 目录结构

```
项目代码/
├── app/
│   ├── api/            # FastAPI 路由
│   ├── agents/         # LangGraph 多 Agent
│   ├── engine/         # 约束求解引擎（OR-Tools）
│   ├── services/       # 业务服务
│   ├── tools/          # MCP 工具 + 外部 API 适配器
│   ├── data/           # ORM + repositories
│   ├── rag/            # 攻略 RAG
│   ├── core/           # 配置/日志/异常/限流
│   └── schemas/        # Pydantic 请求/响应
├── data/seed/          # 厦门景点种子数据
├── deploy/             # docker-compose
├── alembic/            # 数据库迁移
├── scripts/            # 入库/索引脚本
└── tests/              # 测试
```

## 设计文档

详细设计文档见上级目录 `项目设计/`：
- 产品功能.md / 系统设计.md / 约束求解引擎设计.md
- 数据库设计.md / Agent详细设计.md / API接口文档.md

项目上下文见 `CLAUDE.md`。

## 开发里程碑

M1 基座 → M2 引擎 → M3 规划Agent(P0) → M4 重排(P1) → M5 配套 → M6 工程化 → M7 前端(P2)
