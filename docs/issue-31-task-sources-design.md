# #31 任务源同步设计

## 1. 背景

当前 TimeAssistant 已经具备任务、通知、Webhook 等基础能力，但外部任务接入仍是按单一 provider 定制实现，缺少统一的“任务来源”抽象。现状会带来几个问题：

- 无法稳定支持多种来源并存，例如 Todoist、滴答清单、微软 To Do、日历、Memos、自定义 Webhook、第三方 API。
- 无法区分单向同步与双向同步能力。
- 无法在任务层明确标记来源信息，导致前端展示、API 返回、冲突处理和调试都不够清晰。
- 设置页中的来源配置没有形成统一入口，不利于扩展。

## 2. 需求目标

- 支持多任务源并存，并为后续扩展新的任务源保留统一架构。
- 对支持双向同步的来源提供双向同步能力，例如 Todoist 中关闭和 TimeAssistant 中关闭需要双向反映。
- 对只支持单向同步的来源仅做单向导入，例如日历、Memos Webhook。
- 对外部接口创建的任务，要求显式传入来源信息，并在任务中保存和展示。
- 设置页中将“任务源配置”独立成一个配置主题。
- 修复桌面浏览器布局下设置入口缺失的 Bug，问题号 #22。

## 3. 范围

本期重点建设统一任务源基础设施，并完成第一阶段落地：

- 建立统一任务源模型与任务映射模型。
- 扩展任务模型以保存来源信息。
- 重构设置页，新增“任务源”主题。
- 修复桌面端设置入口缺失。
- 将现有 Memos Webhook 能力迁移到统一任务源架构。
- 为后续 Todoist 等双向任务源预留适配器接口。

本期不直接完成所有外部来源的完整接入，优先完成平台化基础。

## 4. 核心设计

### 4.1 统一概念

系统中引入三个核心概念：

- Task Source：任务来源配置。表示一个外部来源实例，例如“我的 Todoist 工作空间”“团队 Memos Webhook”“Outlook Calendar”。
- Task Source Link：内部任务与外部对象之间的映射关系。
- Source Adapter：某类来源的适配器实现，负责拉取、回写、Webhook 处理与能力声明。

### 4.2 来源分类

任务来源按来源类型区分：

- `todo`：Todo 类产品，例如 Todoist、滴答清单、微软 To Do。
- `calendar`：日历类来源，例如 Google Calendar、Outlook Calendar、ICS。
- `webhook`：被动接收外部回调的来源，例如 Memos、自定义系统。
- `api`：第三方系统通过 TimeAssistant 对外接口创建任务。

### 4.3 同步模式

- `import_only`：只从外部进入 TimeAssistant，不向外部回写。
- `bidirectional`：支持双向同步。

不同来源会声明自身 capability，例如：

- Todoist：`todo + bidirectional`
- Calendar：`calendar + import_only`
- Memos：`webhook + import_only`
- External API：`api + import_only`

## 5. 数据模型设计

### 5.1 tasks 扩展

在 `tasks` 表增加来源相关字段：

- `source_kind`
- `source_provider`
- `source_label`
- `source_external_id`
- `source_task_source_id`
- `created_via`

用途：

- 在任务列表和详情中明确展示任务来源。
- 在 API 返回中直接携带来源信息，避免前端依赖额外查询。
- 支持回写时快速定位所属来源实例。

### 5.2 task_sources

新增 `task_sources` 表，替代当前只适合 Webhook 的配置模型。

建议字段：

- `id`
- `user_id`
- `name`
- `provider`
- `source_type`
- `sync_mode`
- `enabled`
- `list_id`
- `auth_config_raw`
- `sync_config_raw`
- `capabilities_raw`
- `endpoint_token`
- `last_synced_at`
- `last_error`
- `created_at`
- `updated_at`

说明：

- `name` 用于用户自定义展示名称。
- `provider` 用于标识具体来源类型，例如 `todoist`、`memos`。
- `endpoint_token` 仅在 Webhook 类型来源上使用。
- `auth_config_raw` 保存 token、client id 等鉴权信息。
- `sync_config_raw` 保存目标清单、默认标签、字段映射等配置。
- `capabilities_raw` 保存适配器声明的能力结果，便于前端展示。

### 5.3 task_source_links

新增 `task_source_links` 表，替代当前的 `webhook_task_links`。

建议字段：

- `id`
- `task_source_id`
- `task_id`
- `resource_type`
- `external_id`
- `external_parent_id`
- `external_etag`
- `external_updated_at`
- `last_pulled_at`
- `last_pushed_at`
- `last_sync_direction`
- `last_hash`
- `payload_raw`
- `created_at`
- `updated_at`

用途：

- 记录内部任务与外部对象映射。
- 支持 Webhook 场景的一对一或一对多映射。
- 支持轮询同步中的去重、增量同步和冲突判断。

## 6. 适配器设计

定义统一适配器接口，所有来源按 provider 实现：

- `get_capabilities()`
- `validate_config(payload)`
- `pull_changes(task_source, cursor=None)`
- `apply_inbound_change(task_source, change)`
- `create_remote_task(task_source, task)`
- `update_remote_task(task_source, task, link)`
- `complete_remote_task(task_source, task, link)`
- `reopen_remote_task(task_source, task, link)`
- `delete_remote_task(task_source, task, link)`
- `handle_webhook(task_source, payload)` 可选

说明：

- 单向来源只实现入站相关接口。
- 双向来源需要实现创建、更新、完成、重开、删除等回写接口。
- 业务层只依赖统一接口，不直接依赖具体 provider 细节。

## 7. 同步流程设计

### 7.1 入站同步

- 外部任务通过轮询、Webhook 或 API 请求进入系统。
- 适配器将外部对象转换为统一 change 描述。
- 系统按 `task_source_links` 判断是创建新任务还是更新既有任务。
- 写入任务时同步更新 `tasks.source_*` 字段。

### 7.2 出站同步

- 仅对 `bidirectional` 来源生效。
- 当内部任务发生关键状态变化时，触发适配器回写。
- 第一阶段仅回写以下字段：
  - `status`
  - `title`
  - `description`
  - `start_at`
  - `due_date`
  - `deleted`

### 7.3 冲突策略

第一阶段采用：

- `last_write_wins`
- 结合 `external_updated_at` 与内部 `updated_at` 做基础比较

后续可以再增强更细粒度的字段级冲突处理。

## 8. API 设计

### 8.1 任务来源管理

新增接口：

- `GET /api/task-sources`
- `POST /api/task-sources`
- `GET /api/task-sources/<id>`
- `PATCH /api/task-sources/<id>`
- `DELETE /api/task-sources/<id>`
- `POST /api/task-sources/<id>/sync`
- `GET /api/task-sources/providers`

### 8.2 任务接口扩展

`POST /api/tasks`、`PATCH /api/tasks/<id>` 和任务详情返回中扩展来源信息。

任务返回增加：

```json
{
  "source": {
    "kind": "todo",
    "provider": "todoist",
    "label": "Work Todoist",
    "external_id": "123456",
    "sync_mode": "bidirectional"
  }
}
```

### 8.3 外部系统创建任务接口

新增或扩展外部调用接口，要求调用方显式传入来源：

```json
{
  "title": "同步来的任务",
  "list_id": 1,
  "source": {
    "provider": "custom_api",
    "label": "My Integration",
    "external_id": "abc-123"
  }
}
```

要求：

- 接口调用创建的任务必须记录来源。
- 缺失来源时返回校验错误。

## 9. 设置页设计

设置页一级主题调整为：

- 账号
- 任务源
- 通知
- LLM

“任务源”主题中展示所有来源实例，并按卡片方式管理，包含：

- 来源名称
- 来源类型
- Provider
- 同步方式
- 目标清单
- 启用状态
- 最近同步时间
- 最近错误信息
- 凭据配置
- 测试连接
- 立即同步

现有 Webhook 配置迁移到“任务源”主题下，不再单独作为一级主题。

## 10. #22 Bug 修复设计

问题：

- 桌面端任务页左侧 rail 区域只有退出按钮，没有设置入口。
- 移动端底部导航存在设置入口，桌面端反而缺失。

修复方案：

- 在桌面端左侧 rail 中增加设置按钮。
- 保持移动端底部设置入口不变。
- 如有必要，在主任务区 header 再增加一个次级设置入口，提高可发现性。

## 11. 迁移策略

### 11.1 历史 Webhook 配置迁移

- 将原 `webhook_configs` 中的配置迁移为 `task_sources` 中 `source_type=webhook` 的记录。
- 将原 `webhook_task_links` 迁移到 `task_source_links`。
- 原 `memos` 配置中的默认标签、Secret、目标清单等迁移到 `sync_config_raw`。

### 11.2 历史任务迁移

- 历史手动创建任务补默认来源：
  - `source_kind=manual`
  - `source_provider=timeassistant`
  - `source_label=TimeAssistant`
  - `created_via=manual`

## 12. 第一阶段开发计划

1. 修复桌面端设置入口缺失问题。
2. 新增任务来源基础数据模型与迁移。
3. 扩展任务模型来源字段及序列化输出。
4. 新增任务来源管理 API。
5. 将现有 Memos Webhook 迁移到统一任务来源架构。
6. 重构设置页，加入“任务源”主题。
7. 补充相关测试与文档。

## 13. 风险与注意事项

- 不应继续使用“一个用户一个 provider 仅一条配置”的唯一约束，否则会阻碍多实例配置。
- 单向和双向来源必须通过 capability 区分，不能假设所有来源都支持回写。
- 任务来源信息必须直接落在任务主表，不能只依赖 link 表推导。
- 同步逻辑应限制第一阶段支持的字段范围，避免过早引入复杂冲突处理。

## 14. 后续扩展方向

- 接入 Todoist 双向同步。
- 接入滴答清单与微软 To Do。
- 接入日历类单向来源。
- 增加定时增量同步任务。
- 增加失败重试、同步日志和手动冲突处理界面。
