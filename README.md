# TimeAssistant

TimeAssistant 是一个面向个人任务管理的时间助手，支持任务收集、日历视图、提醒通知、外部任务源接入，以及基于 LLM 的周报和规划预案。

当前版本：`1.8.3`

## 适合谁

- 想把任务、日历、提醒和复盘放到一个工具里的人
- 需要把收集箱任务整理进具体计划的人
- 想用 AI 辅助生成短期计划和每周总结的人
- 同时使用 Todoist、Microsoft To Do、滴答清单、日历订阅或 Memos 的用户

## 当前可用能力

- 任务管理：清单、分组、标签、置顶、排序、搜索、截止时间、开始时间、子任务、重复任务
- 时间视图：周、月、三日、日、日志视图，支持拖拽和时间块调整
- 收集箱整理：未排期任务可以交给 AI 生成预案，再接受或拒绝
- AI 能力：
  - 自然语言建任务
  - 一日 / 三日 / 五日规划预案
  - 周报整理与 Markdown 富文本预览
  - 规划偏好学习与历史习惯分析
- 通知提醒：邮件、飞书、钉钉、QQ 机器人、Gotify、Bark
- 外部任务源：
  - Todoist
  - Microsoft To Do
  - 滴答清单 ICS
  - Google Calendar ICS
  - iCloud Calendar ICS
  - Memos Webhook

## 快速开始

### 方式一：本地直接启动

```bash
./scripts/start_local.sh
```

启动后访问：

- Web：`http://127.0.0.1:5001`
- 本地开发后端：`http://127.0.0.1:5002`

这个脚本会自动：

- 使用 `uv` 同步后端依赖（基于 `uv.lock`）
- 检查 `python3`、`npm` 和 `uv`
- 安装缺失的前端依赖
- 启动 Flask 后端和 Vite 前端开发服务

请确保本地已安装 `uv`（例如：`python3 -m pip install --user --upgrade uv`）。

### 方式二：Docker Compose

```bash
cp .env.example .env
docker compose up --build -d
```

启动后访问：

- Web：`http://127.0.0.1:5001`
- API：`http://127.0.0.1:5001/api/...`

SQLite 数据默认保存在本地 `instance/` 目录。

### 方式三：一键本地部署

```bash
./scripts/deploy_local.sh
```

这个脚本会自动生成 `.env`、写入随机 `SECRET_KEY`，并执行 Docker Compose 启动。

## 首次使用建议

1. 注册账号并登录。
2. 在“设置”里先配置通知方式。
3. 如果需要 AI 规划，在“设置 > 规划偏好 / LLM 设置”中配置模型和规划周期。
4. 把任务先丢进收集箱，再去“智能分析”页生成规划预案。
5. 查看周报和预案历史，逐步调整偏好与提醒策略。

## AI 规划说明

- 已有明确 `开始时间 + 截止时间` 的任务会尽量保持不动
- 没有完整时间信息的任务会进入 AI 规划候选
- 规划周期支持 `1 / 3 / 5` 天，可在设置中随时修改
- 预案支持：
  - 邮件预览
  - 页面内预览
  - 接受 / 拒绝
  - 拒绝反馈回流到下一次生成

## 文档入口

- 开发与部署说明：[docs/development.md](docs/development.md)
- 发布流程说明：[docs/release-process.md](docs/release-process.md)
- MR 提交检查清单：[docs/mr-checklist.md](docs/mr-checklist.md)
- 补丁发布流程：[docs/patch-release-process.md](docs/patch-release-process.md)
- API 描述：[docs/openapi.yaml](docs/openapi.yaml)
- MCP HTTP 接入说明：[docs/mcp-usage-http.md](docs/mcp-usage-http.md)
- Postman 集合：[docs/postman/TimeAssistant.postman_collection.json](docs/postman/TimeAssistant.postman_collection.json)
- 本地 Postman 环境：[docs/postman/TimeAssistant.local.postman_environment.json](docs/postman/TimeAssistant.local.postman_environment.json)
- 任务源设计记录：[docs/issue-31-task-sources-design.md](docs/issue-31-task-sources-design.md)

## 注意事项

- 生产环境必须配置强随机 `SECRET_KEY`
- 默认时区是 `Asia/Shanghai`
- 定时任务默认开启，周报和规划会按配置自动生成
