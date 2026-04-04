# TimeAssistant MCP Server 适配 AI Agent 简要设计

更新时间：2026-04-05
关联 Issue：[#98](https://gitea.sunhanwu.cn/sunhanwu/TimeAssistant/issues/98)

## 1. 目标与范围

本设计目标是让 TimeAssistant 作为 MCP Server 对外提供标准能力，支持不同 AI Agent 以统一协议调用任务能力。

首期范围：

- 传输层同时支持 `STDIO` 与 `Streamable HTTP`
- 认证采用机机 Token
- 首期开放任务全量读写工具
- 优先完成 OpenAI Agents/SDK 的兼容验证

不在本期范围：

- 与 MCP Client 连接外部 MCP Server 的反向能力
- 超出任务域的高级 AI 编排能力（如规划工作流自动执行）

## 2. 总体方案（A）

采用“单一工具内核 + 双传输适配层”架构。

### 2.1 架构分层

1. `MCP Server Facade`
   - 统一处理 MCP 生命周期、工具注册、能力发现
   - 挂载两种 transport adapter：`stdio_adapter`、`streamable_http_adapter`

2. `Tool Kernel`
   - 提供稳定工具接口与参数校验
   - 统一调用现有后端 service 层，不直接依赖 ORM 细节

3. `Auth & Policy`
   - 机机 Token 认证
   - 基于 scope 做工具级授权

4. `Observability`
   - 记录 `request_id`、`token_id`、`tool_name`、耗时、结果状态
   - 支持问题追踪与审计

### 2.2 选择该方案的原因

- 避免 STDIO 与 HTTP 两套业务逻辑分叉
- 降低后续新增 Agent 接入成本
- 保持工具契约稳定，内部实现可演进

## 3. 协议与工具契约

### 3.1 首期工具清单

- `tasks.list`
- `tasks.get`
- `tasks.create`
- `tasks.update`
- `tasks.complete`
- `tasks.reopen`
- `tasks.delete`
- `tasks.reorder`

### 3.2 Schema 规范

- 每个工具定义稳定 JSON Schema（参数、必填、枚举、时间格式）
- 所有 transport 使用同一套请求与响应结构
- 时间字段统一时区与格式约定（与现有 API 保持一致）

### 3.3 版本策略

- 工具契约采用 `v1` 稳定策略：只增不改
- 破坏性变更通过新版本工具命名（如 `v2.*`）承载

### 3.4 幂等策略

- 写操作支持 `idempotency_key`（重点覆盖 `create`、`update`）
- 用于应对 Agent 重试导致的重复写风险

## 4. 认证与授权

### 4.1 机机 Token 模型

建议至少包含：

- `token_id`
- `name`
- `scopes`
- `expires_at`
- `status`
- `last_used_at`
- `created_at`

### 4.2 首期 scope 集合

- `tasks.read`
- `tasks.write`
- `tasks.delete`
- `tasks.manage`

### 4.3 认证流程

- HTTP：`Authorization: Bearer <token>`
- 先校验 token 状态与过期，再做 scope 校验
- STDIO 支持可选 token（生产环境建议强制）

### 4.4 安全基线

- token 仅首次签发时展示明文
- 服务端仅保存 token 哈希
- 支持吊销、轮换、过期策略
- 默认记录审计日志

## 5. 错误模型与可观测性

### 5.1 错误分层

1. 协议层（MCP 标准错误）
2. 鉴权层（`unauthorized`、`forbidden`、`token_expired`）
3. 业务层（`task_not_found`、`invalid_status_transition` 等）

### 5.2 日志与追踪

关键观测字段：

- `request_id`
- `transport`
- `tool_name`
- `token_id`
- `latency_ms`
- `error_code`

## 6. 兼容性目标

首期重点验证 OpenAI Agents/SDK：

- 完成“查询 -> 创建 -> 更新 -> 完成 -> 删除”闭环
- 校验 STDIO 与 HTTP 的响应结构一致性
- 校验认证失败、越权、过期、超时等异常行为

## 7. 分阶段落地

### Phase 1

- 建立工具内核
- 打通 Streamable HTTP transport
- 接入机机 Token 鉴权
- 落地核心工具：`list/get/create/update`

### Phase 2

- 补齐其余任务工具
- 接入 STDIO transport
- 完成幂等机制

### Phase 3

- OpenAI Agents/SDK 兼容回归
- 完善文档与示例配置
- 完善监控与审计视图

## 8. 验收标准

- OpenAI Agents/SDK 可稳定调用首期工具完成任务闭环
- 两种传输的工具返回结构一致
- 无效/过期/越权 token 被明确拒绝并可追踪
- 重试场景不产生重复写入

## 9. 仓内扩展与目录草图

本期建议在当前仓库内扩展，不新建代码仓。原因是 MCP 工具层需要复用现有任务 service 与鉴权上下文，同仓落地更快，后续如需拆仓可在接口稳定后再抽离。

建议目录：

- `app/mcp/__init__.py`：MCP 模块入口
- `app/mcp/server.py`：MCP Server Facade，统一注册工具与能力发现
- `app/mcp/entrypoint.py`：统一启动入口，支持 `--transport stdio|http`
- `app/mcp/transports/stdio.py`：STDIO 传输适配
- `app/mcp/transports/http.py`：Streamable HTTP 传输适配
- `app/mcp/toolkit/tasks.py`：任务工具实现（调用 `app/services/tasks/*`）
- `app/mcp/schemas/tasks.py`：工具输入输出 schema
- `app/mcp/auth/token.py`：机机 Token 校验与 scope 授权
- `app/mcp/errors.py`：错误映射（协议/鉴权/业务）
- `app/models/machine_token.py`：机机 Token 数据模型
- `tests/test_mcp_stdio.py`：STDIO 启停与工具调用测试
- `tests/test_mcp_http.py`：HTTP MCP 协议测试
- `tests/test_mcp_auth.py`：token 认证与授权测试
- `docs/mcp-usage-stdio.md`：外部用户接入说明

说明：

- `STDIO` 的本质是“可执行命令进程供 Agent 启动”，不是面向人交互的命令行工具。
- 给其他用户提供 STDIO 能力的关键是发布可安装产物，并提供 MCP 客户端配置片段。

## 10. 最小可运行发布方案

### 10.1 本地产物与入口

- 增加 Python 打包配置（`pyproject.toml` 或 `setup.py`）
- 提供 console script：`timeassistant-mcp`
- 最小启动方式：
  - `timeassistant-mcp --transport stdio --base-url http://127.0.0.1:5001 --token <M2M_TOKEN>`

### 10.2 外部用户使用方式（STDIO）

- 用户安装 wheel 后在 MCP 客户端配置 command 与 args
- MCP 客户端（Claude/Cursor/OpenAI Agents）以本地子进程方式启动 `timeassistant-mcp`
- 工具调用数据通过 stdin/stdout 交换

### 10.3 HTTP 模式（团队共享）

- 远程或多用户场景建议使用 Streamable HTTP
- STDIO 负责本地零网络依赖接入，HTTP 负责集中服务化接入

## 11. CI/CD 设计（自动打包 whl 等产物）

目标：在发布版本时自动完成测试、构建和产物归档，确保其他用户可直接下载并安装。

### 11.1 工作流拆分

建议新增两个工作流：

1. `ci.yml`（每次 PR / push）
   - 运行后端测试（`pytest`）
   - 运行基础静态检查（如 `python -m compileall`）
   - 可选运行前端构建检查

2. `release.yml`（tag 或手动触发）
   - 触发条件：`v*` tag（例如 `v1.8.0`）
   - 安装构建依赖：`build`, `twine`
   - 执行打包：`python -m build`
   - 产出：`dist/*.whl`, `dist/*.tar.gz`
   - 上传产物到 Actions Artifacts
   - 可选：发布到 Gitea Release 附件

### 11.2 发布产物

首期至少输出：

- `wheel`：用于用户快速安装
- `sdist`：用于源码分发与二次构建

可选输出：

- Docker 镜像（含 MCP entrypoint），用于无 Python 环境用户

### 11.3 版本与可追溯性

- 版本号来源与项目 release 一致（`vX.Y.Z`）
- 构建产物文件名带版本号
- 产物元数据包含 commit SHA，便于问题追踪

### 11.4 发布验收

- 使用 Actions 产物执行一次安装验证：
  - `pip install dist/*.whl`
  - `timeassistant-mcp --help`
- 执行最小协议自检：
  - `timeassistant-mcp --transport stdio --self-check`
- 验证通过后再标记 release 为可用
