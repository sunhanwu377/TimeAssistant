# TimeAssistant MCP HTTP 使用说明（v1）

## 1. 目标

本文档说明如何通过 Streamable HTTP 风格入口访问 TimeAssistant 的 MCP 工具能力。

当前入口：`POST /mcp/http`

## 2. 认证方式

- 使用机机 Token
- Header：`Authorization: Bearer <machine_token>`
- Token 需要包含足够 scope

Scope 约定：

- `tasks.read`：`tasks.list`、`tasks.get`、`tasks.calendar`、`tasks.daily_capacity`、`tasks.today`、`tasks.daily_ritual.get`
- `tasks.write`：`tasks.create`、`tasks.update`、`tasks.daily_ritual.save`
- `tasks.manage`：`tasks.complete`、`tasks.reopen`、`tasks.reorder`、`tasks.postpone`、`tasks.daily_ritual.complete`、`tasks.daily_ritual.drift_complete`
- `tasks.delete`：`tasks.delete`

## 3. 请求格式

使用 JSON-RPC 2.0 包装。

### 3.1 列出工具

```json
{
  "jsonrpc": "2.0",
  "id": "1",
  "method": "tools/list",
  "params": {}
}
```

### 3.2 调用工具

```json
{
  "jsonrpc": "2.0",
  "id": "2",
  "method": "tools/call",
  "params": {
    "name": "tasks.create",
    "arguments": {
      "title": "Prepare weekly review",
      "list_id": 1
    }
  }
}
```

### 3.3 读取日历视图

```json
{
  "jsonrpc": "2.0",
  "id": "3",
  "method": "tools/call",
  "params": {
    "name": "tasks.calendar",
    "arguments": {
      "view": "week",
      "date": "2030-01-01",
      "include_unscheduled": "false"
    }
  }
}
```

### 3.4 延后任务

```json
{
  "jsonrpc": "2.0",
  "id": "4",
  "method": "tools/call",
  "params": {
    "name": "tasks.postpone",
    "arguments": {
      "task_id": 123,
      "due_date": "2030-01-01T10:00:00"
    }
  }
}
```

## 4. 错误语义

服务端统一返回 JSON-RPC error，`error.data.code` 用于机器侧分支判断。

常见错误码：

- `unauthorized`
- `token_expired`
- `forbidden`
- `tool_not_found`
- `task_not_found`
- `list_not_found`
- `bad_request`

## 5. 当前限制

- 本期仅开放任务域 MCP 工具
- 未包含写操作幂等 key 持久化
- 自然语言解析与 AI 规划相关接口未开放到 MCP

## 6. Token 管理（用户自助）

可在设置页 `账号设置 -> API Token 管理` 完成创建、查看和吊销。

- 创建时明文 token 仅展示一次
- 系统仅保存 token 哈希，不保存明文
- 默认永不过期，可随时手动吊销

可用接口（JWT 登录态）：

- `GET /api/mcp/tokens`
- `POST /api/mcp/tokens`
- `POST /api/mcp/tokens/<id>/revoke`

## 7. 协议说明

本服务端支持 MCP Streamable HTTP 协议（MCP 2024-11-05）。

### 7.1 握手流程

OpenCode 等标准 MCP 客户端会按以下顺序发起请求：

1. `POST /mcp/http` — `initialize`：客户端发送协议版本和客户端信息，服务端返回 `protocolVersion`、`capabilities`、`serverInfo`
2. `POST /mcp/http` — `notifications/initialized`：客户端发送空通知，确认握手完成
3. `POST /mcp/http` — `tools/list`：客户端请求可用工具清单

### 7.2 响应格式

服务端根据客户端 `Accept` 头自动选择响应格式：

- 包含 `text/event-stream`：返回 SSE 格式（`event: message\ndata: {...}\n\n`）
- 否则：返回标准 JSON（`application/json`）

OpenCode 的 remote MCP 使用 Streamable HTTP 传输，会发送 `Accept: application/json, text/event-stream`，服务端会自动返回 SSE 格式。

### 7.3 支持的方法

| 方法 | 说明 | 认证 |
|------|------|------|
| `initialize` | MCP 握手初始化 | 不需要 |
| `notifications/initialized` | MCP 握手确认（通知） | 不需要 |
| `tools/list` | 列出可用工具 | 需要 Bearer Token |
| `tools/call` | 调用指定工具 | 需要 Bearer Token（含对应 scope） |

## 8. 验证建议

最小连通性验证：

1. `initialize` 成功返回协议信息
2. `tools/list` 成功返回工具清单
3. 依次执行 `tasks.create -> tasks.get -> tasks.update -> tasks.complete -> tasks.reopen -> tasks.delete`
4. 验证 `tasks.calendar`、`tasks.daily_capacity`、`tasks.today`、`tasks.daily_ritual.get`
5. 验证 `tasks.daily_ritual.save`、`tasks.daily_ritual.complete`、`tasks.daily_ritual.drift_complete`、`tasks.postpone`
6. 使用缺失 scope token 调用写工具，确认得到 `forbidden`
7. 使用过期 token 调用，确认得到 `token_expired`

## 9. MCP 客户端配置示例

以下示例使用 HTTP 方式接入本服务：`POST /mcp/http`。

### 9.1 OpenCode 配置示例

OpenCode 使用 `"type": "remote"` 接入远程 HTTP MCP 服务器。

在 `opencode.json` 中配置：

```json
{
  "$schema": "https://opencode.ai/config.json",
  "mcp": {
    "timeassistant": {
      "type": "remote",
      "url": "http://127.0.0.1:5001/mcp/http",
      "headers": {
        "Authorization": "Bearer <YOUR_MCP_MACHINE_TOKEN>"
      },
      "enabled": true
    }
  }
}
```

注意：如果通过 Vite 开发服务器代理访问，需要确保 `vite.config.js` 中包含 `/mcp` 代理规则：

```js
proxy: {
  '/mcp': {
    target: 'http://localhost:5002',
    changeOrigin: true,
  },
}
```

### 9.2 通用 JSON 示例（其他客户端）

```json
{
  "mcpServers": {
    "timeassistant-http": {
      "transport": "http",
      "url": "http://127.0.0.1:5001/mcp/http",
      "headers": {
        "Authorization": "Bearer <YOUR_MCP_MACHINE_TOKEN>"
      }
    }
  }
}
```

### 9.3 OpenAI Agents/SDK 风格（概念示例）

```json
{
  "server_label": "timeassistant-http",
  "server_url": "http://127.0.0.1:5001/mcp/http",
  "auth": {
    "type": "bearer",
    "token": "<YOUR_MCP_MACHINE_TOKEN>"
  }
}
```

说明：

- OpenCode 必须使用 `"type": "remote"`（不支持 `"type": "http"`）
- 服务端支持 MCP Streamable HTTP 协议，会根据 `Accept` 头自动返回 SSE 或 JSON 格式
- 其他客户端配置字段名可能不同，保留三要素：`url`、`Bearer token`、`HTTP transport`
- 生产环境建议使用 HTTPS 地址并定期轮换 Token
