# Development Guide

## Overview

TimeAssistant 使用单仓库结构：

- 后端：Flask + SQLAlchemy + SQLite
- 前端：Vue 3 + Vite
- 定时任务：Flask-APScheduler
- 鉴权：JWT
- 容器部署：单个 Flask 容器同时提供前端静态资源和 `/api/*`

当前版本：`1.8.3`

## Repository Layout

```text
.
├── app/
│   ├── api/
│   ├── common/
│   ├── core/
│   ├── models/
│   ├── services/
│   ├── __init__.py
│   └── extensions.py
├── docs/
├── frontend/
│   ├── src/
│   └── package.json
├── scripts/
│   ├── deploy_local.sh
│   └── start_local.sh
├── tests/
├── instance/
├── docker-compose.yml
├── Dockerfile
├── pyproject.toml
├── uv.lock
└── run.py
```

## Local Development

### Recommended

```bash
./scripts/start_local.sh
```

前置依赖：`python3`、`npm`、`uv`。

默认端口：

- 前端：`5001`
- 后端：`5002`

### Backend Only

```bash
uv sync --frozen
SECRET_KEY=local-dev-secret uv run python run.py
```

## Build And Test

### Backend Tests

```bash
uv sync --frozen
PYTHONPATH=. uv run pytest -q
```

### Frontend Build

```bash
cd frontend
npm run build
```

### Frontend Tests

```bash
cd frontend
npm test
```

## Docker

### Compose

```bash
cp .env.example .env
docker compose up --build -d
```

### One-Command Local Deploy

```bash
./scripts/deploy_local.sh
```

## Release

发布流程说明见：[release-process.md](release-process.md)

补充文档：

- [MR Checklist](mr-checklist.md)
- [Patch Release Process](patch-release-process.md)

推荐发布命令：

```bash
./scripts/release_version.sh 1.8.3
```

然后提交版本变更并创建 annotated tag：

```bash
git commit -m "Release v1.8.3"
git tag -a v1.8.3 -m "Release v1.8.3"
git push origin <branch>
git push origin v1.8.3
```

## Runtime Notes

- Flask 会在启动时执行 `db.create_all()` 并运行兼容性 schema patch
- 前端构建产物会被复制到 `frontend_dist/`，由 Flask 提供静态页面
- 定时任务默认开启，调度器会注册：
  - 到期提醒扫描
  - 任务状态刷新
  - 外部任务源同步
  - 规划预案自动投递
  - 周报自动生成

## Environment Variables

核心变量：

- `SECRET_KEY`：生产必填
- `JWT_EXPIRES_IN`：JWT 过期秒数，默认 `86400`
- `DATABASE_URL`：数据库连接串，默认使用 SQLite
- `TZ`：系统时区，默认 `Asia/Shanghai`
- `ENABLE_SCHEDULER`：是否启用调度器，默认 `true`
- `SCHEDULER_TIMEZONE`：调度器时区
- `SCHEDULER_NOTIFICATION_INTERVAL_SECONDS`：提醒扫描间隔
- `CORS_ALLOWED_ORIGINS`：允许访问后端 API 的来源
- `LOG_LEVEL`：日志级别
- `HEALTH_EXPOSE_DETAIL`：是否在 `/health` 暴露主机指标

`.env.example` 提供了最小可运行配置。

## API And Integration Docs

- OpenAPI: [openapi.yaml](openapi.yaml)
- Postman Collection: [postman/TimeAssistant.postman_collection.json](postman/TimeAssistant.postman_collection.json)
- Local Postman Environment: [postman/TimeAssistant.local.postman_environment.json](postman/TimeAssistant.local.postman_environment.json)

## Feature Status

当前已完成的主要方向：

- 账号系统、JWT 鉴权、密码重置
- 任务 / 清单 / 分组 / 标签 / 子任务 / 重复任务
- 周 / 月 / 三日 / 日 / 日志视图与拖拽调整
- 多通道提醒与测试发送
- LLM 周报、规划预案、自然语言建任务
- 用户规划偏好、偏好学习、可配置规划周期
- 任务源接入：Todoist、Microsoft To Do、滴答清单、Google Calendar、iCloud Calendar、Memos

## Notes For Contributors

- README 面向最终用户，尽量避免把开发细节堆回 README
- 新增接口时优先同步更新 `docs/openapi.yaml` 和 Postman 集合
- 如果新增的是长期维护能力，优先补 Pytest 回归
