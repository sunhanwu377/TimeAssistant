# Gitea 研发、测试、发布协同流程

更新时间：2026-04-08

本文档给 TimeAssistant 提供一套可执行的端到端协同流程，覆盖：需求下发、特性设计、开发实现、问题单处理、修复转测和上线发布。流程基于 Gitea 现有能力（Issue、Label、Milestone、PR、Actions、Release）。

## 适用范围

- 2-8 人研发团队（产品、研发、测试协作）
- 所有提交到 `main` 并进入正式发布的功能、修复、重构与文档变更
- 与现有发布机制保持一致：`vX.Y.Z` tag 触发部署

## 设计原则

- 以 Issue 作为统一承载体，避免需求、设计、开发、测试记录分散
- 以 Label 和状态流转控制过程质量，减少口头约定
- 以 PR + CI 作为代码合入闸门，确保可追溯和可回滚
- 以 tag + Release 作为发布边界，保持线上版本可审计

## 统一工作项模型（Issue 承载）

所有流程实体均使用 Gitea Issue 承载，通过 `type/*` 区分类型：

- `type/requirement`：需求单
- `type/design`：特性设计单
- `type/task`：开发任务单
- `type/bug`：问题单
- `type/release`：发布单（建议启用）

标准关联关系：

- 需求单（父） -> 设计单（子） -> 开发任务单（子）
- 问题单（父） -> 修复任务单（子） -> 转测记录（评论）
- PR 必须关联至少一个 Issue（`Refs #123` 或 `Fixes #123`）

## Label 与状态字典

### 类型标签

- `type/requirement`
- `type/design`
- `type/task`
- `type/bug`
- `type/release`

### 状态标签

- `status/triage`
- `status/design`
- `status/dev`
- `status/code-review`
- `status/testing`
- `status/released`
- `status/blocked`

### 优先级标签

- `priority/P0`
- `priority/P1`
- `priority/P2`
- `priority/P3`

### 严重级别标签（问题单）

- `severity/S0`
- `severity/S1`
- `severity/S2`
- `severity/S3`

### 其他标签

- `kind/hotfix`
- `kind/refactor`
- `risk/high`
- `risk/low`

## 看板与状态流转

统一主流程：

`status/triage -> status/design -> status/dev -> status/code-review -> status/testing -> status/released`

流转门槛：

- `design -> dev`：设计评审通过（设计单勾选通过）
- `dev -> code-review`：开发任务 DoD 完成
- `code-review -> testing`：PR 合并且 CI 全通过
- `testing -> released`：测试通过并进入发布版本

阻塞规则：

- 任意阶段可进入 `status/blocked`
- 必须在评论中写明 blocker、责任人、预计解除时间

## 端到端流程

### 1) 需求下发

1. 新建 `type/requirement + status/triage` Issue
2. 指定优先级、里程碑（Milestone）、责任人
3. 完成需求模板中的目标、范围、验收标准
4. 评审通过后进入 `status/design`

### 2) 特性设计

1. 新建 `type/design` Issue，关联需求单
2. 输出方案、数据/接口变更、风险与回滚策略
3. 设计评审通过后，状态进入 `status/dev`

### 3) 开发实现

1. 基于设计拆分 `type/task` 开发任务
2. 分支建议：`feature/<issue-id>-<short-desc>`
3. 提交 PR，并在描述中引用需求单/设计单/任务单
4. 合入前必须通过：
   - `uv sync --frozen && PYTHONPATH=. uv run pytest -q`
   - `cd frontend && npm test`
   - `cd frontend && npm run build`

### 4) 转测与验证

1. PR 合并后，关联 Issue 进入 `status/testing`
2. 在 Issue 评论中按“转测模板”填写环境、版本、步骤、回归点
3. 测试通过后保留验证结论，等待纳入发布
4. 测试失败则回流 `status/dev`，补充失败原因与复现信息

### 5) 上线发布

1. 创建或更新 `type/release` 发布单
2. 按现有流程更新版本号并提交
3. 创建并推送 `vX.Y.Z` annotated tag
4. 由 Gitea Actions 自动部署
5. 创建 Gitea Release，回写关联 Issue 为 `status/released`

## 问题单修复转测流程

1. 新建 `type/bug + status/triage + severity/Sx`
2. 评估优先级（`priority/Px`）后转 `status/dev`
3. 修复分支建议：`bugfix/<issue-id>-<short-desc>`
4. PR 合并后填写“转测评论模板”，Issue 转 `status/testing`
5. 测试通过：
   - 若已发布，直接 `status/released`
   - 若待发布，保持 `status/testing`，发布后再转 `status/released`
6. 测试失败：
   - reopen 问题单
   - 回流 `status/dev`
   - 记录失败原因和下一次验证范围

## Gitea 模板落地规范

建议在仓库创建以下模板文件：

- `.gitea/ISSUE_TEMPLATE/01-requirement.md`
- `.gitea/ISSUE_TEMPLATE/02-feature-design.md`
- `.gitea/ISSUE_TEMPLATE/03-dev-task.md`
- `.gitea/ISSUE_TEMPLATE/04-bug.md`
- `.gitea/ISSUE_TEMPLATE/05-release.md`
- `.gitea/PULL_REQUEST_TEMPLATE.md`

### 需求单模板（01-requirement.md）

```md
## 背景
- 业务背景：
- 触发原因：
- 目标用户：

## 目标与范围
- 目标（可量化）：
- In Scope：
- Out of Scope：

## 需求描述
- 用户故事：作为___，我希望___，从而___
- 关键场景：
- 异常场景：

## 验收标准（必须可测试）
- [ ] AC1：
- [ ] AC2：
- [ ] AC3：

## 约束与依赖
- 时间约束：
- 外部依赖：
- 合规/安全约束：

## 发布与回滚要求
- 发布窗口要求：
- 回滚策略：

## 关联信息
- 设计单：#（后补）
- 开发任务：#（后补）
- Milestone：
- Priority：P0/P1/P2/P3
```

### 特性设计模板（02-feature-design.md）

```md
## 关联需求
- Requirement: #<id>

## 设计目标
- 本次设计要解决的问题：
- 不解决的问题：

## 方案概览
- 架构变更：
- 模块影响：
- 数据流：

## 详细设计
- 接口/契约变更：
- 数据结构/DB 变更：
- 配置项变更：
- 兼容性策略：

## 风险与权衡
- 备选方案对比：
- 已选方案原因：
- 主要风险与缓解：

## 测试设计
- 单元测试：
- 集成测试：
- 回归点：
- 验收脚本：

## 发布设计
- Feature Flag（如有）：
- 灰度策略：
- 回滚策略：

## 评审结论
- [ ] 设计评审通过
- Reviewer：
- 评审时间：
```

### 开发任务模板（03-dev-task.md）

```md
## 关联
- Requirement: #<id>
- Design: #<id>

## 开发内容
- 子功能：
- 改动文件/模块：
- 非功能影响（性能/安全/稳定性）：

## 完成标准（DoD）
- [ ] 代码实现完成
- [ ] 自测通过
- [ ] 后端测试通过（uv sync --frozen && PYTHONPATH=. uv run pytest -q）
- [ ] 前端测试通过（cd frontend && npm test）
- [ ] 前端构建通过（cd frontend && npm run build）
- [ ] 文档更新（如涉及）

## 转测信息
- 测试环境：
- 测试数据准备：
- 验证重点：

## 关联 MR
- MR: !<id>
```

### 问题单模板（04-bug.md）

```md
## 问题描述
- 现象：
- 实际结果：
- 期望结果：

## 影响评估
- 严重级别：S0/S1/S2/S3
- 影响范围：
- 是否线上：
- 是否可绕过：

## 复现信息
- 环境（prod/staging/dev）：
- 版本（vX.Y.Z / commit）：
- 复现步骤：
1.
2.
3.

## 定位信息
- 初步怀疑模块：
- 日志/报错：
- 附件（截图/链路）：

## 修复与验证
- 修复方案：
- 回归范围：
- 转测人：
- 验证结论：
```

### 发布单模板（05-release.md）

```md
## 发布信息
- 目标版本：vX.Y.Z
- 发布类型：PATCH/MINOR/MAJOR
- 发布窗口：

## 包含内容
- Requirement 列表：#...
- Bug 列表：#...
- MR 列表：!...

## 发布前检查
- [ ] 所有关联 MR 已合并到 main
- [ ] 测试通过且结果有效
- [ ] 版本号已更新（app/core/version.py）
- [ ] Tag 已创建并与版本一致
- [ ] 回滚方案已确认

## 发布结果
- Tag：
- Workflow Run：
- Gitea Release 链接：
- 是否成功：
- 异常与处置：
```

### PR 模板（.gitea/PULL_REQUEST_TEMPLATE.md）

```md
## 背景
- 关联需求：#...
- 关联设计：#...
- 关联任务/问题：#...

## 改动点
- 改动 1
- 改动 2

## 测试结果
- [ ] uv sync --frozen && PYTHONPATH=. uv run pytest -q
- [ ] cd frontend && npm test
- [ ] cd frontend && npm run build
- [ ] 最小可用路径验证（如涉及接口/通知/任务源/AI）

## 风险与回滚
- 风险点：
- 回滚方式：

## 转测说明
- 测试环境：
- 验证范围：
- 不在本次验证范围：
```

## Gitea Actions 门禁建议

建议新增并维护以下工作流：

- `.gitea/workflows/pr-gate.yml`
  - 校验 PR 描述包含关联 Issue
  - 校验测试项已填写
  - 执行后端/前端测试与构建
- `.gitea/workflows/post-merge-testing.yml`
  - 合并后自动提醒转测
  - 自动打 `status/testing`（或提示维护者手动执行）
- `.gitea/workflows/docker-deploy.yml`
  - 保持现有规则：仅 `vX.Y.Z` tag 触发，校验 tag 与 `app/core/version.py` 一致
- `.gitea/workflows/release-sync.yml`
  - 发布成功后回写关联 Issue 状态与发布信息

## 角色职责（RACI）

- Product Owner：需求定义与验收（A/R）
- Tech Lead：设计评审、技术风险把控（A/R）
- Developer：开发实现、单元/集成自测（R）
- QA：测试设计、转测结论、回归范围确认（A/R）
- Release Owner（可由 TL 兼任）：版本发布与回滚指挥（A/R）

## SLA 建议

- `P0/S0`：2 小时内响应，24 小时内给出修复或绕过方案
- `P1/S1`：当天响应，2 个工作日内修复并转测
- `P2/S2`：3 个工作日内纳入计划
- `P3/S3`：进入 backlog，按版本窗口处理

## Hotfix 特殊流程

- 问题单必须打 `kind/hotfix`
- 分支命名：`hotfix/<issue-id>-<short-desc>`
- 仅允许最小必要修复，不夹带重构
- 走独立 PATCH tag 发布（例如 `v1.8.4`）
- 发布后 24 小时内补复盘评论：根因、监控缺口、防复发动作

## 度量与持续改进

建议每周追踪以下指标：

- 需求 lead time（requirement -> released）
- 问题修复 lead time（bug -> released）
- MR 一次通过率
- 转测驳回率（testing 回流 dev）
- Hotfix 占比
