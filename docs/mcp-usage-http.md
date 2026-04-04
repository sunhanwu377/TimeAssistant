# TimeAssistant MCP HTTP 使用说明（v1）

## 1. 目标

本文档说明如何通过 Streamable HTTP 风格入口访问 TimeAssistant 的 MCP 工具能力。

当前入口：`POST /mcp/http`

## 2. 认证方式

- 使用机机 Token
- Header：`Authorization: Bearer <machine_token>`
- Token 需要包含足够 scope

Scope 约定：

- `tasks.read`：`tasks.list`、`tasks.get`
- `tasks.write`：`tasks.create`、`tasks.update`
- `tasks.manage`：`tasks.complete`、`tasks.reopen`、`tasks.reorder`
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

## 6. Token 管理（用户自助）

可在设置页 `账号设置 -> API Token 管理` 完成创建、查看和吊销。

- 创建时明文 token 仅展示一次
- 系统仅保存 token 哈希，不保存明文
- 默认永不过期，可随时手动吊销

可用接口（JWT 登录态）：

- `GET /api/mcp/tokens`
- `POST /api/mcp/tokens`
- `POST /api/mcp/tokens/<id>/revoke`

## 7. 验证建议

最小连通性验证：

1. `tools/list` 成功返回工具清单
2. 依次执行 `tasks.create -> tasks.get -> tasks.update -> tasks.complete -> tasks.reopen -> tasks.delete`
3. 使用缺失 scope token 调用写工具，确认得到 `forbidden`
4. 使用过期 token 调用，确认得到 `token_expired`

## 8. MCP 客户端配置示例（JSON）

以下示例使用 HTTP 方式接入本服务：`POST /mcp/http`。

### 8.1 通用 JSON 示例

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

### 8.2 OpenAI Agents/SDK 风格（概念示例）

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

- 若你的客户端配置字段名不同，请保留三要素：`url`、`Bearer token`、`HTTP transport`
- 生产环境建议使用 HTTPS 地址并定期轮换 Token
