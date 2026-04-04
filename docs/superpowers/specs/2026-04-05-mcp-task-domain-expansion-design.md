# MCP Task Domain Expansion Design

日期：2026-04-05

## 1. Goal

扩展 TimeAssistant 的 HTTP MCP 能力，使其覆盖任务域中除 AI/自然语言相关能力外的主要用户接口，同时检查并最小修正 MCP Streamable HTTP 协议层与 OpenCode、Codex 等客户端的兼容性。

本次只覆盖任务域，不扩展到用户偏好、MCP token 自助管理等其他业务域。

## 2. Scope

纳入本次 MCP 暴露范围的任务域能力：

- 已有工具：`tasks.list`、`tasks.get`、`tasks.create`、`tasks.update`、`tasks.complete`、`tasks.reopen`、`tasks.delete`、`tasks.reorder`
- 新增只读工具：`tasks.calendar`、`tasks.daily_capacity`、`tasks.today`、`tasks.daily_ritual.get`
- 新增写入/管理工具：`tasks.daily_ritual.save`、`tasks.daily_ritual.complete`、`tasks.daily_ritual.drift_complete`、`tasks.postpone`
- 增强现有 `tasks.list`，使其覆盖现有任务检索的非 AI 过滤面

不纳入本次范围：

- `tasks.natural-language`
- `tasks.natural-language/parse`
- 任何 AI 规划、AI 解析、自动编排相关接口
- 非任务域接口
- STDIO transport

## 3. Recommended Approach

采用最小改动方案，继续沿用当前单文件任务工具注册与分发结构，在 `app/mcp/toolkit/tasks.py` 内扩展工具定义、scope 映射和分发逻辑。

备选方案评估：

- 方案 A，单文件扩展，推荐。优点是与现有 MCP 结构一致，改动最小，测试与文档成本最低。
- 方案 B，按查询/动作/仪式拆分多个 toolkit 文件。优点是结构更清晰，但会引入额外重构成本，不符合本次最小正确修改目标。
- 方案 C，直接复用 HTTP 路由做 MCP 适配。优点是行为更贴近现有 API，但会把路由层请求语义耦合进 MCP，不利于后续维护与测试。

## 4. Tool Surface Design

### 4.1 Final Tool Set

保留现有工具：

- `tasks.list`
- `tasks.get`
- `tasks.create`
- `tasks.update`
- `tasks.complete`
- `tasks.reopen`
- `tasks.delete`
- `tasks.reorder`

新增工具：

- `tasks.calendar`
- `tasks.daily_capacity`
- `tasks.today`
- `tasks.daily_ritual.get`
- `tasks.daily_ritual.save`
- `tasks.daily_ritual.complete`
- `tasks.daily_ritual.drift_complete`
- `tasks.postpone`

### 4.2 Naming Rules

- MCP 工具命名继续使用 `tasks.*` 命名空间
- 为了保持现有兼容性，`/tasks/<id>/move` 继续由 `tasks.reorder` 表达，不新增 `tasks.move`
- HTTP path 中的中划线在 MCP 中转换为下划线或层级点号，以保持工具名可读性与稳定性

### 4.3 Enhanced `tasks.list`

`tasks.list` 的输入 schema 从当前的最小集合扩展为接近 HTTP `/tasks` 查询面，支持：

- `list_id`
- `list_ids`
- `status`
- `priority`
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
- `recent_days`
- `exclude_recent_days`
- `paginate`
- `page`
- `page_size`

返回行为与现有 HTTP API 对齐：

- 当 `paginate=false` 或未传时，返回任务数组
- 当 `paginate=true` 时，返回包含 `items`、`pagination`、`stats` 的对象

## 5. Architecture And Data Flow

### 5.1 Protocol Layer

`app/mcp/server.py` 继续负责：

- `initialize`
- `notifications/initialized`
- `tools/list`
- `tools/call`
- MCP 认证与 scope 校验
- 根据 `Accept` 头返回 JSON 或 SSE

本次不新增新的 transport，也不改变现有 `POST /mcp/http` 入口。

### 5.2 Toolkit Layer

`app/mcp/toolkit/tasks.py` 继续作为任务域 MCP 工具的唯一注册入口，负责：

- 工具定义注册
- scope 要求映射
- 参数基本校验
- 调用服务层与序列化输出
- 将业务错误转换为 `McpError`

### 5.3 Service Reuse

实现优先复用现有 service 层，而不是直接复用 HTTP route 函数。

预计复用来源包括：

- `app/services/tasks/*`
- `app/services/daily_capacity.py`
- `app/services/tasks/today.py`
- `app/services/daily_rituals.py`

如果个别能力目前只在 route 中编排而未抽到 service 层，则做最小抽取，确保 MCP 与 HTTP 共用同一业务逻辑，而不是复制路由代码。

## 6. Authorization Design

不新增 scope，继续使用现有四类 scope：

- `tasks.read`
- `tasks.write`
- `tasks.manage`
- `tasks.delete`

工具到 scope 的映射：

- `tasks.read`：`tasks.list`、`tasks.get`、`tasks.calendar`、`tasks.daily_capacity`、`tasks.today`、`tasks.daily_ritual.get`
- `tasks.write`：`tasks.create`、`tasks.update`、`tasks.daily_ritual.save`
- `tasks.manage`：`tasks.complete`、`tasks.reopen`、`tasks.reorder`、`tasks.postpone`、`tasks.daily_ritual.complete`、`tasks.daily_ritual.drift_complete`
- `tasks.delete`：`tasks.delete`

这样可保持：

- 现有 token 模型不变
- 现有 token 创建接口不变
- 旧 token 行为稳定，不需要迁移

## 7. Compatibility Review Targets

本次会把 `app/mcp/server.py` 纳入兼容性检查，目标客户端包括：

- OpenCode remote MCP
- Codex / OpenAI Agents 一类基于 Streamable HTTP 的 MCP 客户端
- 其他遵循标准握手流程的 JSON-RPC MCP 客户端

重点检查点：

### 7.1 Initialize Compatibility

- `initialize` 返回必须包含 `protocolVersion`、`capabilities`、`serverInfo`
- `protocolVersion` 保持与当前服务端声明一致
- 返回结构需保持标准 JSON-RPC result 包装

### 7.2 Notification Compatibility

- 保持支持 `notifications/initialized`
- 检查当前对 `initialized` 的兼容处理是否会与标准客户端冲突
- 对 notification 请求，避免返回多余非标准负载

### 7.3 Response Negotiation

- 保持 `Accept` 包含 `text/event-stream` 时返回 SSE
- 对只接受 JSON 的客户端继续返回 `application/json`
- 检查 OpenCode 当前 `Accept: application/json, text/event-stream` 的行为是否可稳定工作

### 7.4 Session Header Behavior

- 检查 `Mcp-Session-Id` 在 initialize、后续 tools 调用、GET SSE、DELETE session 之间的行为是否一致
- 若现状不会被客户端实际使用，则至少保证不会误导客户端或返回自相矛盾的 session 行为

### 7.5 Error Semantics

- 保持 JSON-RPC error 结构稳定
- 继续返回可供 agent 分支判断的 `error.data.code`
- 检查 HTTP 状态码与 JSON-RPC error 的组合是否会引发主流客户端兼容问题

兼容性处理原则：

- 若现状已兼容，则补测试锁定行为
- 若发现与 OpenCode/Codex 明显不兼容点，则做最小修正
- 不因兼容性检查而重构整个协议层

## 8. Error Handling

新增工具继续沿用现有错误模型：

- 参数错误：`bad_request`
- 任务不存在：`task_not_found`
- 任务列表不存在：`list_not_found`
- 鉴权失败：`unauthorized`
- token 过期：`token_expired`
- scope 不足：`forbidden`

对于日期和时间类参数：

- 继续复用现有 `parse_iso_datetime` 与相关 service 校验逻辑
- 尽量保持和 HTTP API 一致的错误文本，减少前后协议面差异

## 9. Testing Strategy

测试以 `tests/test_mcp_http.py` 为主，补充端到端 MCP HTTP 覆盖。

### 9.1 Tool Discovery

- `tools/list` 返回新增工具名

### 9.2 Scope Enforcement

- 只读工具在 `tasks.read` 下可调用
- 写/管理工具在 scope 不足时返回 `forbidden`

### 9.3 Query And View Tools

- `tasks.list` 增强参数至少覆盖代表性过滤组合
- `tasks.calendar` 有成功路径
- `tasks.daily_capacity` 有成功路径
- `tasks.today` 有成功路径

### 9.4 Ritual Tools

- `tasks.daily_ritual.get` 成功返回
- `tasks.daily_ritual.save` 成功保存
- `tasks.daily_ritual.complete` 成功完成
- `tasks.daily_ritual.drift_complete` 成功完成漂移卡片

### 9.5 Task Actions

- `tasks.postpone` 成功更新 `due_date`
- `tasks.postpone` 对非法 `due_date` 返回 `bad_request`

### 9.6 Protocol Compatibility

- `initialize` 返回结构验证
- `notifications/initialized` 行为验证
- JSON 与 SSE 协商至少各有一条验证
- 如协议层有最小修正，则补对应回归测试

## 10. Files To Modify

主要修改文件：

- `app/mcp/toolkit/tasks.py`
- `app/mcp/schemas/tasks.py`
- `tests/test_mcp_http.py`
- `docs/mcp-usage-http.md`

可能涉及但应尽量少改的文件：

- `app/mcp/server.py`
- `app/services/daily_rituals.py`
- `app/services/daily_capacity.py`
- `app/services/tasks/today.py`
- `app/services/tasks/service.py`

## 11. Success Criteria

完成后应满足：

- MCP 可覆盖任务域主要非 AI 能力
- 任务域 MCP 工具面与现有 HTTP 业务能力基本对齐
- OpenCode 可稳定完成握手、列工具、调工具
- Codex 类 Streamable HTTP 客户端不会因协议细节被阻塞
- 现有 MCP token 与 scope 体系无需迁移
- 文档、schema、测试三者一致

## 12. Implementation Notes

- 本次优先做最小正确改动，不主动拆分 toolkit 文件
- 不新增幂等机制，这不属于本次范围
- 不进行 git commit，除非用户明确要求
