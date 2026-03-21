# TimeAssistant Backend

一个基于 Flask + SQLite 的轻量级时间管理后端，提供用户认证、任务列表管理、任务管理、搜索、截止日期、任务完成/重开/延期等完整 RESTful 接口，并支持 Docker 一键部署。

## 功能清单

- 用户注册 / 登录，基于 JWT 鉴权
- 任务列表（List）创建 / 查询 / 修改 / 删除
- 任务创建 / 查询 / 修改 / 删除
- 任务完成、重开、延期
- 截止日期管理
- 简单搜索与筛选
- SQLite 数据持久化
- Pytest 单元测试
- Docker / Docker Compose 一键部署
- OpenAPI 文档，方便前端集成

## 项目结构

```text
.
├── app/
│   ├── __init__.py
│   ├── auth.py
│   ├── config.py
│   ├── extensions.py
│   ├── models.py
│   ├── tasks.py
│   └── utils.py
├── docs/
│   └── openapi.yaml
├── tests/
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
└── run.py
```

## 本地启动

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python run.py
```

服务启动后默认监听 `http://127.0.0.1:5000`。

## Docker 启动

```bash
docker compose up --build
```

服务启动后默认监听 `http://127.0.0.1:5000`，SQLite 数据文件会持久化到本地 `instance/` 目录。

## 认证方式

注册或登录成功后会返回 JWT：

```text
Authorization: Bearer <token>
```

## 常用接口

### 认证

- `POST /api/auth/register`
- `POST /api/auth/login`

### 任务列表

- `GET /api/lists`
- `POST /api/lists`
- `GET /api/lists/{list_id}`
- `PATCH /api/lists/{list_id}`
- `DELETE /api/lists/{list_id}`

### 任务

- `GET /api/tasks`
- `POST /api/tasks`
- `GET /api/tasks/{task_id}`
- `PATCH /api/tasks/{task_id}`
- `DELETE /api/tasks/{task_id}`
- `POST /api/tasks/{task_id}/complete`
- `POST /api/tasks/{task_id}/reopen`
- `POST /api/tasks/{task_id}/postpone`

支持的查询参数：

- `list_id`
- `status`
- `q`
- `due_before`
- `due_after`

详细 API 定义见 [docs/openapi.yaml](docs/openapi.yaml)。

## 运行测试

```bash
pytest
```
