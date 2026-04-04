# MCP Token 用户自助管理设计

更新时间：2026-04-05  
关联：Issue #98（HTTP MCP 支持后续能力）

## 1. 目标与范围

本设计在现有 HTTP MCP 能力基础上，补齐“用户自助管理 Machine Token”的最小闭环，支持：

- 在设置页账号设置中创建 MCP Token
- 查看当前账号下已创建 Token 列表（无明文）
- 吊销 Token

本期明确约束：

- 权限模型为“用户只能管理自己的 Token”
- Token 明文仅在创建成功时返回一次
- 默认永不过期
- scope 默认全选，可手动取消

## 2. 非目标

- 管理员跨用户管理 Token
- Token 编辑（修改 scope、重命名）
- Token 分组、标签、搜索、分页
- 独立安全中心页面（沿用设置页账号设置区块）

## 3. 架构与边界

### 3.1 后端

- 复用现有 `MachineToken` 数据模型与 `machine_tokens` 表
- 新增用户态 API（JWT 鉴权）用于 Token 管理
- 维持 MCP HTTP 鉴权链路：`Bearer <machine_token>` -> 哈希匹配 -> 状态/过期/scope 校验

### 3.2 前端

- 在 `frontend/src/components/SettingsPage.vue` 的 `account` 分区新增「API Token 管理」子区块
- 使用当前设置页的消息反馈机制（`setMessage` / `setError`）
- 与现有账号密码修改区块并列展示，不引入新路由

## 4. 数据模型与展示字段

`machine_tokens` 核心字段：

- `id`
- `name`
- `token_hash`（仅存哈希）
- `scopes_raw`
- `status`（`active` / `revoked`）
- `expires_at`（本期默认 `null`，表示永不过期）
- `last_used_at`
- `created_at`
- `user_id`

对前端返回统一投影：

- `id, name, scopes, status, expires_at, last_used_at, created_at, token_masked`

其中 `token_masked` 采用可读掩码（例如 `ta_****abcd` 风格），仅作识别展示，不可用于鉴权。

## 5. API 设计

统一前缀：`/api/mcp/tokens`（JWT 必须）

### 5.1 列表

- `GET /api/mcp/tokens`
- 返回：当前用户全部 Token（不含明文）

### 5.2 创建

- `POST /api/mcp/tokens`
- 请求体：
  - `name: string`
  - `scopes: string[]`（默认全选，由前端提交）
  - `never_expires: true`（本期固定为 true）
- 返回：
  - `token: string`（仅本次响应出现）
  - `token_record: {...masked_fields...}`

### 5.3 吊销

- `POST /api/mcp/tokens/<int:id>/revoke`
- 行为：仅允许吊销本人 token，置 `status=revoked`
- 返回：吊销后的 `token_record`

### 5.4 错误模型

- `400` 参数错误（name/scopes）
- `401` JWT 缺失或失效
- `403` 越权操作他人 token
- `404` token 不存在

## 6. 前端交互设计

账号设置区新增三部分：

1. 创建表单
   - 名称输入
   - scope 多选（默认全选，可取消）
   - 过期策略显示为“永不过期（本期固定）”

2. 一次性明文展示
   - 创建成功后显示 token 明文
   - 强提示“离开后无法再次查看”
   - 提供复制按钮

3. Token 列表
   - 字段：名称、scope、状态、创建时间、最近使用时间、过期时间
   - 每项操作：吊销（active 时可用）
   - 吊销后即时刷新状态

## 7. 安全与审计

- 明文 token 不入库，仅保存哈希
- 默认永不过期，但建议文档强调轮换策略
- MCP 鉴权命中后更新 `last_used_at`，用于审计
- 被吊销 token 再访问 MCP 时返回 `unauthorized`

## 8. 测试与验收

### 8.1 后端测试

- 创建 token 成功并返回一次性明文
- 列表接口不返回明文
- 非本人 token 吊销返回 `403`
- 吊销后 token 无法访问 `/mcp/http`
- scope 校验仍按工具要求生效

### 8.2 前端验证

- 创建表单 scope 默认全选
- 成功后展示一次性明文并可复制
- 列表展示与状态刷新正确
- 吊销确认与反馈正确

### 8.3 验收闭环

1. 设置页创建 token
2. 使用 token 调用 MCP 工具成功
3. 设置页吊销 token
4. 同 token 再次调用 MCP 工具失败

## 9. 风险与后续演进

当前风险：默认永不过期可能增加长期泄露风险。  
缓解手段：依赖吊销与审计字段，文档强调轮换。

后续可演进：

- 增加到期时间选项（7/30/90 天）
- 增加 token 重命名与 scope 编辑
- 增加管理员治理能力与组织级策略
