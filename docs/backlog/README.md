# TimeAssistant Backlog

更新时间：2026-03-27

本目录用于把以下两份规划文档拆成可执行的 issue backlog，并按优先级整理：

- [AI 与用户体验改进规划](../ai-ux-improvement-plan.md)
- [当前架构与演进方向](../architecture-current-and-evolution.md)

说明：

- 原始规划文档保留不变，本目录只承载拆分后的执行项。
- `P0` 表示应优先进入近期版本或迭代。
- `P1` 表示中期应推进的能力建设。
- `P2` 表示长期增强项或在前置条件完成后再推进的工作。
- 每条 backlog 都独立成一个文档，方便单独跟踪、评论和开发。
- 本索引文档记录每个任务当前状态，默认使用 `未完成`。

建议使用方式：

1. 先按 `P0` 目录建立当前版本和下个版本的 issue。
2. 再从 `P1` 目录中选择需要提前做基础设施铺垫的项。
3. `P2` 目录保留为中长期路线图，不建议一次性全部立项。
4. 每完成一个任务时，更新本索引文档中的状态。

## 状态约定

- `未完成`：尚未开始或未达到验收标准
- `进行中`：已经开始开发，但尚未完成
- `已完成`：已满足文档中的验收标准
- `已取消`：需求不再推进或被替代

## P0

| ID | 任务 | 状态 | 文档 |
| --- | --- | --- | --- |
| P0-01 | 任务预计时长字段与基础交互 | 未完成 | [P0-01](./p0/p0-01-estimated-duration.md) |
| P0-02 | 今日容量与过载提示 | 未完成 | [P0-02](./p0/p0-02-daily-capacity.md) |
| P0-03 | AI 规划解释卡片 | 未完成 | [P0-03](./p0/p0-03-ai-explanations.md) |
| P0-04 | 延期率、计划命中率与周报增强 | 未完成 | [P0-04](./p0/p0-04-planning-quality-metrics.md) |
| P0-05 | 快速捕获入口 | 未完成 | [P0-05](./p0/p0-05-quick-capture.md) |
| P0-06 | Planning 服务拆分 | 未完成 | [P0-06](./p0/p0-06-planning-service-split.md) |
| P0-07 | 数据库迁移体系落地 | 未完成 | [P0-07](./p0/p0-07-db-migrations.md) |
| P0-08 | 前端 API 层与状态层基础整理 | 未完成 | [P0-08](./p0/p0-08-frontend-api-and-state.md) |
| P0-09 | Today 视图最小可用版本 | 未完成 | [P0-09](./p0/p0-09-today-view-mvp.md) |
| P0-10 | 规划与执行行为埋点第一版 | 未完成 | [P0-10](./p0/p0-10-planning-events-v1.md) |

## P1

| ID | 任务 | 状态 | 文档 |
| --- | --- | --- | --- |
| P1-01 | 每日规划 Ritual | 未完成 | [P1-01](./p1/p1-01-daily-planning-ritual.md) |
| P1-02 | 周目标层 | 未完成 | [P1-02](./p1/p1-02-weekly-goals.md) |
| P1-03 | 改期次数与改期原因体系 | 未完成 | [P1-03](./p1/p1-03-postpone-reasons.md) |
| P1-04 | Worker 化第一阶段 | 未完成 | [P1-04](./p1/p1-04-worker-phase-1.md) |
| P1-05 | 任务拆分建议 | 未完成 | [P1-05](./p1/p1-05-task-breakdown.md) |
| P1-06 | 晚间收尾与明日预排 | 未完成 | [P1-06](./p1/p1-06-evening-shutdown.md) |
| P1-07 | 任务与规划事件模型正式化 | 未完成 | [P1-07](./p1/p1-07-event-model.md) |
| P1-08 | 前端模块化重组 | 未完成 | [P1-08](./p1/p1-08-frontend-modularization.md) |
| P1-09 | 计划质量评分器 | 未完成 | [P1-09](./p1/p1-09-plan-quality-score.md) |
| P1-10 | 专注块 / 缓冲块最小版本 | 未完成 | [P1-10](./p1/p1-10-focus-and-buffer-blocks.md) |

## P2

| ID | 任务 | 状态 | 文档 |
| --- | --- | --- | --- |
| P2-01 | 动态重排引擎 | 未完成 | [P2-01](./p2/p2-01-dynamic-rescheduling.md) |
| P2-02 | 主动 AI 助手 | 未完成 | [P2-02](./p2/p2-02-proactive-ai-assistant.md) |
| P2-03 | 个人执行画像 | 未完成 | [P2-03](./p2/p2-03-execution-profile.md) |
| P2-04 | 实际耗时采集与估算校准 | 未完成 | [P2-04](./p2/p2-04-actual-duration-and-calibration.md) |
| P2-05 | 多端快速入口 | 未完成 | [P2-05](./p2/p2-05-multi-entry-capture.md) |
| P2-06 | Insights 页面 | 未完成 | [P2-06](./p2/p2-06-insights-page.md) |
| P2-07 | 任务源与 AI 协同策略 | 未完成 | [P2-07](./p2/p2-07-task-source-ai-strategy.md) |
| P2-08 | 多实例部署与作业安全 | 未完成 | [P2-08](./p2/p2-08-multi-instance-safety.md) |
| P2-09 | 计划变更审计与回滚 | 未完成 | [P2-09](./p2/p2-09-plan-audit-and-rollback.md) |
| P2-10 | 面向 AI 的规则引擎抽象 | 未完成 | [P2-10](./p2/p2-10-planning-rule-engine.md) |
