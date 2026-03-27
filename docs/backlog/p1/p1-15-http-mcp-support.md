# P1-15 支持 HTTP 格式的 MCP 协议

优先级：P1
状态：未完成
关联 Issue：[#98](https://gitea.sunhanwu.top/sunhanwu/TimeAssistant/issues/98)
任务类型：架构演进

## 目标

让 TimeAssistant 支持通过 HTTP 方式接入 MCP Server，而不只限于本地进程模式。

## 范围

- 明确项目内 MCP Client / 集成层的抽象边界
- 支持以 HTTP 方式配置和连接 MCP Server
- 处理基础的超时、认证、错误提示与重试策略
- 补充最小可用的文档与示例配置

## 验收标准

- 可以通过 HTTP 地址成功连接至少一种 MCP Server
- 连接失败、认证失败、超时等场景有明确报错
- 配置方式与现有本地 MCP 配置兼容或迁移路径清晰
- 文档中说明 HTTP MCP 的配置方法与限制

## 依赖

- `P0-13`
- `P1-13`
