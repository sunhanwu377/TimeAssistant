# TimeAssistant

一个单仓库的时间管理应用：后端基于 Flask + SQLite，前端基于 Vue 3 + Vite。开发阶段前后端分离，Docker 部署阶段由单个 Flask 容器同时提供页面和 `/api/*` 接口。

当前版本：`1.6.8`

## 项目概览

- 前端框架：`Vue 3 + Vite`
- 后端框架：`Flask`
- 数据存储：`SQLite`
- 定时任务：`Flask-APScheduler`
- 鉴权方式：`JWT`
- 文档输出：`OpenAPI + Postman`
- 部署方式：`本地启动脚本 / Docker / Docker Compose`

## 已完成功能

- [x] 用户注册 / 登录，基于 JWT 鉴权
- [x] 任务列表（List）创建 / 查询 / 修改 / 删除
- [x] 清单分组：支持多个清单归组、组内折叠、顶置与解散
- [x] 任务创建 / 查询 / 修改 / 删除
- [x] 任务完成、重开、延期
- [x] 标签、提醒时间、清单内排序、置顶
- [x] 多通知渠道提醒：邮件、飞书、钉钉、QQ 机器人、Gotify、Bark
- [x] 用户级通知参数配置与任务级提醒方式选择
- [x] 可扩展 Webhook 模块，支持对外接收第三方事件并转换为任务
- [x] `memos` webhook checklist 同步到 task
- [x] LLM 模块：每周任务总结、未来三日任务安排建议
- [x] 用户确认后应用 LLM 排期建议
- [x] 面向周 / 月 / 三日 / 日 / 日志的时间视图
- [x] 前端已接入 `GET /api/tasks/calendar`，统一周 / 月 / 未安排任务聚合逻辑
- [x] 日历视图支持直接创建任务、跨天拖拽、同日时间轴拖拽与起止时间拉伸
- [x] 时间轴任务卡支持按清单颜色区分，并随空间自适应展示标题、时间、提醒、重复、标签等信息
- [x] 四象限与兼容旧三档的任务优先级策略
- [x] 重复任务：支持每天、每周、工作日、每月 recurrence 规则
- [x] 子任务：支持 task 下挂可独立完成和排序的子任务
- [x] 基于 Flask-APScheduler 的持久化定时提醒任务
- [x] 自然语言创建定时任务
- [x] 自然语言重复规则解析：支持“下周一上午九点每周例会”这类表达
- [x] 控制台与文件日志、请求 ID、异常日志
- [x] 截止日期管理
- [x] 统一搜索与筛选
- [x] SQLite 数据持久化
- [x] Pytest 单元测试
- [x] Docker / Docker Compose 一键部署
- [x] OpenAPI 文档，方便前端集成
- [x] Postman 导入文件
- [x] Vue 前端页面：登录、清单切换、任务查看、普通建任务、自然语言建任务
- [x] 前端左侧清单 / 分组导航、清单颜色标识与全局 / 分组 / 清单范围切换
- [x] 单容器 Docker 部署：同一端口提供前端页面和 `/api/*` 接口

## 前端未接入的后端接口

以下清单基于 `2026-03-24` 当前代码状态整理，表示“后端已提供，但 Vue 前端尚未直接调用”的接口或能力。

### 列表与任务

- `GET /api/lists/{list_id}`：单个清单详情
- `GET /api/tasks/{task_id}`：单个任务详情

### 子任务

- `GET /api/tasks/{task_id}/subtasks`
- `POST /api/tasks/{task_id}/subtasks`
- `PATCH /api/subtasks/{subtask_id}`
- `DELETE /api/subtasks/{subtask_id}`
- `POST /api/subtasks/{subtask_id}/complete`
- `POST /api/subtasks/{subtask_id}/reopen`

### 标签与通知

- `POST /api/tags`：手动创建标签
- `GET|PUT /api/user-preferences`：获取 / 保存用户规划偏好与学习开关
- `GET|PUT|DELETE /api/notify-configs/feishu`：飞书通知配置
- `POST /api/notify-configs/{provider}/test`：发送测试通知，便于联调当前通道
- `GET|PUT|DELETE /api/notify-configs/dingtalk`：钉钉通知配置
- `GET|PUT|DELETE /api/notify-configs/qq`：QQ 机器人通知配置
- `DELETE /api/notify-configs/{provider}`：删除通知配置
- `DELETE /api/webhook-configs/{provider}`：删除 webhook 配置
- `GET /api/webhook-configs`：Webhook 配置列表
- `POST /api/notifications/process-due`：手动触发到期提醒扫描

### LLM

- `DELETE /api/llm-config`
- `POST /api/llm/weekly-summary`
- `POST /api/llm/schedule-suggestions/generate`
- `GET /api/llm/schedule-suggestions`
- `GET /api/llm/plan-proposals`
- `POST /api/llm/plan-proposals/generate`
- `GET /api/llm/plan-proposals/respond?token=...&action=accept|reject`
- `POST /api/llm/schedule-suggestions/{suggestion_id}/accept`
- `POST /api/llm/schedule-suggestions/{suggestion_id}/reject`

### Webhook 外部入口

- `POST /api/webhooks/{provider}/{endpoint_token}`：这类接口用于第三方系统回调，不属于前端页面直接调用范围

## 待开发任务清单

结合当前“后端已具备但前端尚未接入”的能力，下一阶段更适合优先落地下面这些任务：

### P0：直接补齐现有能力

- `子任务联动`：在任务详情页接入子任务的增删改、完成 / 重开和排序
- `通知配置删除入口`：设置页补上删除 / 重置通知配置
- `Webhook 配置删除入口`：设置页补上 webhook 删除、重建和状态提示
- `补齐通知 provider`：把飞书、钉钉、QQ 机器人配置页接到现有通知接口

### P1：增强智能与自动化

- `LLM 周报入口`：在设置页或侧栏增加每周总结生成
- `LLM 排期建议工作流`：补齐建议生成、查看、接受、拒绝的完整前端流程
- `标签创建管理`：在前端提供标签管理入口，支持手动创建、颜色预览和筛选
- `手动触发提醒扫描`：为测试或运维场景提供只读调试入口

### P2：产品能力继续扩展

- `更完整的拖拽式时间块`：继续补齐参考线、跨列高亮、更多细粒度交互
- `专注番茄钟`：记录专注时段和任务实际耗时
- `任务依赖关系`：支持“先完成 A 才能开始 B”
- `共享列表 / 团队协作`：支持列表共享、指派、评论和操作记录
- `日历集成`：接入 Google Calendar / CalDAV / iCloud Calendar
- `智能排期反馈`：在用户接受或拒绝 LLM 建议后学习偏好
- `任务模板`：沉淀周报、发布、复盘等常见流程模板

## 适合优先做的下一步

如果按“已有后端能力可快速变成用户可见功能”的优先级排序，建议先做：

1. 子任务联动
2. 补齐通知 provider
3. LLM 排期建议工作流
4. 标签创建管理
5. 通用子弹窗 / 表单组件抽离

## 项目结构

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
├── frontend/
│   ├── src/
│   └── package.json
├── docs/
│   └── openapi.yaml
├── scripts/
│   ├── deploy_local.sh
│   └── start_local.sh
├── tests/
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
└── run.py
```

## 本地启动

推荐直接使用本地启动脚本：

```bash
./scripts/start_local.sh
```

脚本行为：

- 自动检查 `python3` 和 `npm`
- 若后端依赖缺失，会自动执行 `python3 -m pip install -r requirements.txt`
- 若前端依赖未安装，会先执行 `frontend/npm install`
- 后端启动在 `5002`
- 前端 Vite 开发服务器启动在 `5001`
- 浏览器只需要访问 `http://127.0.0.1:5001`
- 所有 `/api/*` 与 `/health` 请求都会由前端代理到后端

如果你只想单独启动后端，仍然可以执行：

```bash
SECRET_KEY=local-dev-secret python run.py
```

默认监听 `http://127.0.0.1:5001`。

`GET /health` 会返回服务状态和当前版本号，例如：

```json
{
  "status": "ok",
  "version": "1.6.8"
}
```

## Docker 启动

```bash
cp .env.example .env
# 填入强随机 SECRET_KEY 后执行
# 默认容器时区为 UTC+8（Asia/Shanghai），可按需修改 TZ / SCHEDULER_TIMEZONE
docker compose up --build -d
```

服务启动后：

- 页面入口：`http://127.0.0.1:5001`
- API 入口：`http://127.0.0.1:5001/api/...`

SQLite 数据文件会持久化到本地 `instance/` 目录，前端静态资源在镜像构建阶段打包并由 Flask 统一提供。

## 本地一键部署

```bash
./scripts/deploy_local.sh
```

脚本行为：

- 若根目录不存在 `.env`，会基于 `.env.example` 自动生成
- 自动写入一个强随机 `SECRET_KEY`
- 执行 `docker compose up --build -d`
- 启动单个应用容器

## 运行测试

```bash
PYTHONPATH=. pytest -q
cd frontend && npm test
```

后端测试环境会自动使用内置 `test-secret`，无需手动设置 `SECRET_KEY`。

前端当前包含一个零依赖的时区回归测试，重点覆盖“`+08:00` 数据在非 `Asia/Shanghai` 浏览器时区下的日历渲染与拖拽”。

## 环境变量速查

- `SECRET_KEY`：生产必填，用于 JWT 签名。
- `JWT_EXPIRES_IN`：JWT 过期秒数，默认 86400。
- `LOG_LEVEL`：日志级别，默认 INFO。
- `ENABLE_SCHEDULER`：是否启用定时任务，默认 true。
- `TZ`：容器系统时区，默认 `Asia/Shanghai`（UTC+8）。
- `SCHEDULER_TIMEZONE`：定时任务时区，默认 `Asia/Shanghai`。
- `DATABASE_URL`：数据库连接串，未设置时使用内置 SQLite。
- `HEALTH_EXPOSE_DETAIL`：是否在 `/health` 输出主机指标，默认 true。
- `CORS_ALLOWED_ORIGINS`：允许访问后端 API 的前端来源列表。

## 本地开发端口约定

- `5001`：前端开发入口
- `5002`：本地脚本启动时的后端端口
- Docker 部署时只有一个端口：`5001`

## 生产部署提示

- 启动前务必提供强度足够的 `SECRET_KEY`。
- 可直接使用 `ProductionConfig` 作为配置入口。
- 如果对外暴露 `/health`，建议设置 `HEALTH_EXPOSE_DETAIL=false` 以减少主机信息暴露。
- Docker 部署时前端和后端共用 `5001` 端口，浏览器端所有接口均使用 `/api/*` 前缀。

## 版本规则

项目版本格式采用 `major.minor.patch`，当前版本为 `1.6.8`。

- 每次提交代码前，先更新版本号
- 变更较大时，版本号增加 `0.1.0`
- 变更较小时，版本号增加 `0.0.1`

## Gitea CI/CD

项目已提供 Gitea Actions 工作流 [`.gitea/workflows/docker-deploy.yml`](/Users/sunhanwu/Documents/work2026/TimeAssistant/.gitea/workflows/docker-deploy.yml)。

当 `main` 分支有新的 push 时，工作流会自动：

- 拉取最新代码
- 构建 Docker 镜像
- 重新部署容器

使用前请确认：

- Gitea 已启用 Actions
- Runner 具备 `linux_amd64:host` 标签
- Runner 所在机器已安装 Docker 和 Docker Compose
- 如果需要生产密钥，请在 Gitea 仓库 Secrets 中配置 `SECRET_KEY`
- 可选配置 `JWT_EXPIRES_IN`，默认值为 `86400`

如果你的 runner 不是 host 模式，而是 docker 模式，需要额外挂载宿主机的 `/var/run/docker.sock`，否则工作流里的 Docker 命令无法直接控制宿主机容器。

## GitHub Actions CI/CD

项目已提供 GitHub Actions 工作流 [`.github/workflows/docker-deploy.yml`](/Users/sunhanwu/Documents/work2026/TimeAssistant/.github/workflows/docker-deploy.yml)。

它与 Gitea 版本行为一致，在 `main` 分支有新的 push 时会自动：

- 拉取最新代码
- 构建 Docker 镜像
- 重建并启动容器

使用前请确认：

- GitHub Actions runner 使用 `self-hosted`
- Runner 所在机器已安装 Docker 和 Docker Compose
- 仓库 Secrets 中已配置 `SECRET_KEY`
- 可选配置 `JWT_EXPIRES_IN`，默认值为 `86400`

如果使用的是 GitHub 托管 runner，这个工作流无法直接更新你的服务器容器。要实现自动部署，runner 必须部署在目标服务器上，或者你需要改成 SSH 远程部署方案。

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
- `GET /api/tasks/calendar`
- `POST /api/tasks`
- `POST /api/tasks/natural-language`
- `GET /api/tasks/{task_id}`
- `PATCH /api/tasks/{task_id}`
- `DELETE /api/tasks/{task_id}`
- `POST /api/tasks/{task_id}/move`
- `POST /api/tasks/{task_id}/complete`
- `POST /api/tasks/{task_id}/reopen`
- `POST /api/tasks/{task_id}/postpone`
- `GET /api/tasks/{task_id}/subtasks`
- `POST /api/tasks/{task_id}/subtasks`
- `PATCH /api/subtasks/{subtask_id}`
- `DELETE /api/subtasks/{subtask_id}`
- `POST /api/subtasks/{subtask_id}/complete`
- `POST /api/subtasks/{subtask_id}/reopen`
- `GET /api/tags`
- `POST /api/tags`

任务支持的提醒相关字段：

- `start_at`
- `reminder_at`
- `notify_enabled`
- `notify_offset_minutes`
- `notify_channels`
- `notify_at`
- `notified_at`

任务也支持重复规则字段：

- `recurrence_rule`：`daily / weekly / weekdays / monthly`
- `recurrence_interval`：重复间隔，默认 `1`
- `recurrence_days`：仅 `weekly` 使用，周一到周日用 `0-6`
- `recurrence_end_at`：重复结束时间

重复任务在调用 `POST /api/tasks/{task_id}/complete` 时，会保留当前任务的完成记录，并自动生成下一次待办任务。

任务详情接口会直接返回：

- `subtask_count`
- `completed_subtask_count`
- `subtasks`

自然语言建任务示例：

```json
{
  "text": "今天下午三点完成代码开发",
  "list_id": 1,
  "notify_enabled": true,
  "notify_offset_minutes": 30,
  "notify_channels": ["feishu"]
}
```

支持自动解析重复规则的示例：

```json
{
  "text": "下周一上午九点每周例会",
  "list_id": 1
}
```

上述请求会自动生成：

- `start_at` / `due_date`：`2026-03-23T09:00:00` 这类解析后的时间
- `recurrence_rule`：`weekly`
- `recurrence_interval`：`1`
- `recurrence_days`：`[0]`

当前自然语言解析已支持：

- 相对日期：`今天`、`明天`、`后天`
- 周表达：`本周一`、`下周一`、`星期三`
- 时段表达：`上午`、`中午`、`下午`、`晚上`
- 每周重复表达：`每周例会`、`每周周三复盘`

自然语言时间解析由 [`app/common/nlp_util.py`](/Users/sunhanwu/Documents/work2026/TimeAssistant/app/common/nlp_util.py) 中的 `NLPUtil` 负责，内部使用第三方时间解析库，并在项目内补充了中文周表达与每周重复规则的归一化逻辑。

任务接口中的 `tags` 字段支持自动补全标签：

- 创建或更新 task 时如果传入新的 `tags`
- 系统会自动为当前用户创建缺失的 tag 记录
- 后续可直接通过 `GET /api/tags` 查询并复用

### 通知配置

- `GET /api/notify-configs`
- `GET /api/notify-configs/{provider}`
- `PUT /api/notify-configs/{provider}`
- `DELETE /api/notify-configs/{provider}`
- `POST /api/notifications/process-due`

### Webhook

- `GET /api/webhook-configs`
- `GET /api/webhook-configs/{provider}`
- `PUT /api/webhook-configs/{provider}`
- `DELETE /api/webhook-configs/{provider}`
- `POST /webhooks/{provider}/{endpoint_token}`

当前已支持：

- `memos`

`memos` Webhook 支持的事件：

- `memo.created`
- `memo.updated`
- `memo.deleted`

`memos` 当前只解析 `data.content` 中 Markdown checklist 风格的 todo 行：

- `+ [ ] 待办事项`
- `+ [x] 已完成事项`

处理规则：

- `memo.created`：为解析出的每个 todo 项分别创建一个 task
- `memo.updated`：同步对应 todo 项的标题和完成状态
- 非 checklist 内容：忽略，不创建 task

典型请求体示例：

```json
{
  "event": "memo.created",
  "timestamp": 1710000000,
  "data": {
    "id": 123,
    "content": "今天学了 webhook",
    "visibility": "PUBLIC",
    "creator": {
      "id": 1,
      "name": "alice"
    },
    "createdTs": 1710000000,
    "updatedTs": 1710000000
  }
}
```

字段解析规则：

- `event`：决定创建、更新或删除 task
- `data.id`：作为外部资源唯一标识，绑定到内部 task
- `data.content`：作为 task 标题和描述的主要来源
- `data.visibility`、`creator`、`createdTs`、`updatedTs`：保留在原始 webhook 载荷映射中，便于后续扩展

### LLM

- `GET /api/llm-config`
- `PUT /api/llm-config`
- `DELETE /api/llm-config`
- `POST /api/llm/weekly-summary`
- `POST /api/llm/schedule-suggestions/generate`
- `GET /api/llm/schedule-suggestions`
- `GET /api/llm/plan-proposals`
- `POST /api/llm/plan-proposals/generate`
- `GET /api/llm/plan-proposals/respond?token=...&action=accept|reject`
- `POST /api/llm/schedule-suggestions/{id}/accept`
- `POST /api/llm/schedule-suggestions/{id}/reject`

当前 LLM 模块支持两类能力：

- 每周任务总结：根据近一周任务生成总结，并可复用现有通知渠道推送给用户
- 三日任务安排：对未来三天的待办生成建议排期，尤其针对没有明确开始时间或截止时间的 task 给出建议开始/截止时间
- 三日规划预案：把固定任务和 LLM 生成的补排期建议打包为预案，通过邮件发送 accept / reject 链接，点击无需登录
- 个性化规划偏好：支持配置工作、学习、周末娱乐、节假日娱乐核心时间段，并把这些偏好传递给大模型
- 偏好学习：可按用户设置开启，从历史任务时间分布中总结习惯并作为规划上下文输入模型

飞书通知支持两种模式：

- 自定义机器人 `webhook_url`
- 应用机器人 `client_id/client_secret + receive_id_type + receive_id`

如果你只有飞书应用的 `client id` 和 `secret`，还需要补充一个消息接收对象，例如群聊 `chat_id` 或用户 `open_id`，系统才能发送通知。

排期建议默认不会直接生效，只有用户调用 `accept` 接口后，建议中的 `start_at` / `due_date` 才会写回 task。
已有明确 `start_at` 和 `due_date` 的任务不会被 LLM 改动，只作为规划上下文参与排期。
规划邮件会按天预览未来三日的最终安排视图，包含固定任务与待确认建议。

### 定时提醒

项目已集成 `Flask-APScheduler`，会自动注册多个持久化任务：

- 每 `60` 秒扫描一次应发送的任务提醒
- 每周日 `21:00` 生成并发送下周一到周三的三日规划预案
- 每周三 `21:00` 生成并发送周四到周六的三日规划预案

调度任务会通过 `SQLAlchemyJobStore` 固化到 SQLite 的 `scheduler_jobs` 表中，因此进程重启后会自动恢复，不会因为重启丢失定时任务。

相关环境变量：

- `ENABLE_SCHEDULER`：是否启用调度器，默认 `true`
- `SCHEDULER_NOTIFICATION_INTERVAL_SECONDS`：扫描间隔秒数，默认 `60`
- `SCHEDULER_PLAN_DELIVERY_HOUR`：三日规划发送小时，默认 `21`
- `SCHEDULER_PLAN_DELIVERY_MINUTE`：三日规划发送分钟，默认 `0`
- `PLAN_PROPOSAL_TOKEN_EXPIRES_IN`：邮件 accept / reject 链接有效期秒数，默认 `604800`
- `SCHEDULER_MISFIRE_GRACE_TIME`：任务误触发补偿秒数，默认 `300`

## 日志

项目已接入统一日志系统，默认同时输出到控制台和 `instance/logs/time_assistant.log`。

日志内容包括：

- 应用启动和配置加载
- HTTP 请求方法、路径、状态码、耗时
- `X-Request-ID` 生成与透传
- 未捕获异常堆栈
- 调度器注册、启动和通知发送结果

相关环境变量：

- `LOG_LEVEL`：默认 `INFO`
- `LOG_DIR`：默认 `instance/logs`
- `LOG_FILE_NAME`：默认 `time_assistant.log`
- `LOG_MAX_BYTES`：单个日志文件大小上限，默认 `5242880`
- `LOG_BACKUP_COUNT`：日志轮转保留数量，默认 `5`

支持的 provider：

- `email`
- `feishu`
- `dingtalk`
- `qq`
- `gotify`
- `bark`

支持的查询参数：

- `list_id`
- `status`
- `priority`
  支持 `q1/q2/q3/q4` 四象限，兼容旧值 `high/medium/low`
- `q`
- `tag`
- `pinned`
- `due_before`
- `due_after`
- `reminder_before`
- `notify_enabled`
- `notify_channel`
- `time_field`
- `time_from`
- `time_to`

统一任务搜索示例：

```text
GET /api/tasks?status=pending&priority=q1&tag=work&time_field=start_at&time_from=2026-03-24T00:00:00&time_to=2026-03-30T23:59:59
```

时间视图示例：

```text
GET /api/tasks/calendar?view=week&date=2026-03-25
GET /api/tasks/calendar?view=month&date=2026-04-01&include_unscheduled=false
```

日历视图返回：

- `days`：周视图 7 天，月视图按日历格返回完整周区间
- `unscheduled_tasks`：未设置 `start_at` / `due_date` 的任务
- `summary`：已排期任务数、未排期任务数、天数

这部分接口适合和当前 LLM 三日排期建议一起使用：用户接受排期建议后，任务会立即出现在周/月时间视图中。

详细 API 定义见 [docs/openapi.yaml](docs/openapi.yaml)。

## Postman 导入

已提供可直接导入 Postman 的文件：

- Collection: [`docs/postman/TimeAssistant.postman_collection.json`](/Users/sunhanwu/Documents/work2026/TimeAssistant/docs/postman/TimeAssistant.postman_collection.json)
- Environment: [`docs/postman/TimeAssistant.local.postman_environment.json`](/Users/sunhanwu/Documents/work2026/TimeAssistant/docs/postman/TimeAssistant.local.postman_environment.json)

建议导入顺序：

1. 先导入 environment
2. 再导入 collection
3. 先执行 `Auth / Login`，它会自动把返回的 JWT 写入 `token`
4. 再执行 `Create List` 和 `Create Task`，它们会自动更新 `listId`、`taskId`
