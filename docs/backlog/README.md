# TimeAssistant Backlog

更新时间：2026-04-01

本目录用于把以下两份规划文档拆成可执行的 issue backlog，并按优先级整理：

- [AI 与用户体验改进规划](../ai-ux-improvement-plan.md)
- [当前架构与演进方向](../architecture-current-and-evolution.md)
- [可维护性与可运维性评估](../maintainability-and-operability-review.md)
- [安全性评估与安全演进](../security-review-and-evolution.md)

说明：

- 原始规划文档保留不变，本目录只承载拆分后的执行项。
- `P0` 表示应优先进入近期版本或迭代。
- `P1` 表示中期应推进的能力建设。
- `P2` 表示长期增强项或在前置条件完成后再推进的工作。
- 每条 backlog 都独立成一个文档，方便单独跟踪、评论和开发。
- 本索引文档记录每个任务当前状态，默认使用 `未完成`。
- 每个任务都标注一个主类型：`竞争力特性 / 架构演进 / 维护性 / 安全性`。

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

| ID | 任务 | 类型 | 状态 | Issue | 文档 |
| --- | --- | --- | --- | --- | --- |
| P0-01 | 任务预计时长字段与基础交互 | 竞争力特性 | 已完成 | - | [P0-01](./p0/p0-01-estimated-duration.md) |
| P0-02 | 今日容量与过载提示 | 竞争力特性 | 已完成 | - | [P0-02](./p0/p0-02-daily-capacity.md) |
| P0-03 | AI 规划解释卡片 | 竞争力特性 | 已完成 | - | [P0-03](./p0/p0-03-ai-explanations.md) |
| P0-04 | 延期率、计划命中率与周报增强 | 竞争力特性 | 已完成 | [#60](https://gitea.sunhanwu.top/sunhanwu/TimeAssistant/issues/60) | [P0-04](./p0/p0-04-planning-quality-metrics.md) |
| P0-05 | 快速捕获入口 | 竞争力特性 | 已完成 | [#61](https://gitea.sunhanwu.top/sunhanwu/TimeAssistant/issues/61) | [P0-05](./p0/p0-05-quick-capture.md) |
| P0-06 | Planning 服务拆分 | 架构演进 | 未完成 | [#62](https://gitea.sunhanwu.top/sunhanwu/TimeAssistant/issues/62) | [P0-06](./p0/p0-06-planning-service-split.md) |
| P0-07 | 数据库迁移体系落地 | 架构演进 | 未完成 | [#63](https://gitea.sunhanwu.top/sunhanwu/TimeAssistant/issues/63) | [P0-07](./p0/p0-07-db-migrations.md) |
| P0-08 | 前端 API 层与状态层基础整理 | 架构演进 | 未完成 | [#64](https://gitea.sunhanwu.top/sunhanwu/TimeAssistant/issues/64) | [P0-08](./p0/p0-08-frontend-api-and-state.md) |
| P0-09 | Today 视图最小可用版本 | 竞争力特性 | 未完成 | [#65](https://gitea.sunhanwu.top/sunhanwu/TimeAssistant/issues/65) | [P0-09](./p0/p0-09-today-view-mvp.md) |
| P0-10 | 规划与执行行为埋点第一版 | 架构演进 | 未完成 | [#66](https://gitea.sunhanwu.top/sunhanwu/TimeAssistant/issues/66) | [P0-10](./p0/p0-10-planning-events-v1.md) |
| P0-11 | 健康检查增强与关键作业状态可见性 | 维护性 | 未完成 | [#67](https://gitea.sunhanwu.top/sunhanwu/TimeAssistant/issues/67) | [P0-11](./p0/p0-11-health-readiness-and-job-status.md) |
| P0-12 | SQLite 备份与恢复脚本 | 维护性 | 未完成 | [#69](https://gitea.sunhanwu.top/sunhanwu/TimeAssistant/issues/69) | [P0-12](./p0/p0-12-backup-and-restore.md) |
| P0-13 | 配置校验与启动 Fail-Fast | 维护性 | 未完成 | [#68](https://gitea.sunhanwu.top/sunhanwu/TimeAssistant/issues/68) | [P0-13](./p0/p0-13-config-validation-and-fail-fast.md) |
| P0-14 | 发布后自动验证与失败阶段通知 | 维护性 | 未完成 | [#70](https://gitea.sunhanwu.top/sunhanwu/TimeAssistant/issues/70) | [P0-14](./p0/p0-14-post-deploy-verification.md) |
| P0-15 | Secret 管理与安全配置基线 | 安全性 | 未完成 | [#71](https://gitea.sunhanwu.top/sunhanwu/TimeAssistant/issues/71) | [P0-15](./p0/p0-15-secrets-and-security-baseline.md) |
| P0-16 | 登录与敏感接口限流、防滥用保护 | 安全性 | 未完成 | [#72](https://gitea.sunhanwu.top/sunhanwu/TimeAssistant/issues/72) | [P0-16](./p0/p0-16-rate-limit-and-abuse-protection.md) |
| P0-17 | 任务冲突检测算法 | 竞争力特性 | 未完成 | [#128](https://gitea.sunhanwu.top/sunhanwu/TimeAssistant/issues/128) | [P0-17](./p0/p0-17-task-conflict-detection.md) |
| P0-18 | 任务紧急度-重要度矩阵 | 竞争力特性 | 未完成 | [#129](https://gitea.sunhanwu.top/sunhanwu/TimeAssistant/issues/129) | [P0-18](./p0/p0-18-task-urgency-importance-matrix.md) |

## P1

| ID | 任务 | 类型 | 状态 | Issue | 文档 |
| --- | --- | --- | --- | --- | --- |
| P1-01 | 每日规划 Ritual | 竞争力特性 | 未完成 | [#73](https://gitea.sunhanwu.top/sunhanwu/TimeAssistant/issues/73) | [P1-01](./p1/p1-01-daily-planning-ritual.md) |
| P1-02 | 周目标层 | 竞争力特性 | 已完成 | [#74](https://gitea.sunhanwu.top/sunhanwu/TimeAssistant/issues/74) | [P1-02](./p1/p1-02-weekly-goals.md) |
| P1-03 | 改期次数与改期原因体系 | 竞争力特性 | 未完成 | [#75](https://gitea.sunhanwu.top/sunhanwu/TimeAssistant/issues/75) | [P1-03](./p1/p1-03-postpone-reasons.md) |
| P1-04 | Worker 化第一阶段 | 架构演进 | 未完成 | [#76](https://gitea.sunhanwu.top/sunhanwu/TimeAssistant/issues/76) | [P1-04](./p1/p1-04-worker-phase-1.md) |
| P1-05 | 任务拆分建议 | 竞争力特性 | 未完成 | [#77](https://gitea.sunhanwu.top/sunhanwu/TimeAssistant/issues/77) | [P1-05](./p1/p1-05-task-breakdown.md) |
| P1-06 | 晚间收尾与明日预排 | 竞争力特性 | 未完成 | [#78](https://gitea.sunhanwu.top/sunhanwu/TimeAssistant/issues/78) | [P1-06](./p1/p1-06-evening-shutdown.md) |
| P1-07 | 任务与规划事件模型正式化 | 架构演进 | 未完成 | [#79](https://gitea.sunhanwu.top/sunhanwu/TimeAssistant/issues/79) | [P1-07](./p1/p1-07-event-model.md) |
| P1-08 | 前端模块化重组 | 架构演进 | 未完成 | [#80](https://gitea.sunhanwu.top/sunhanwu/TimeAssistant/issues/80) | [P1-08](./p1/p1-08-frontend-modularization.md) |
| P1-09 | 计划质量评分器 | 竞争力特性 | 未完成 | [#81](https://gitea.sunhanwu.top/sunhanwu/TimeAssistant/issues/81) | [P1-09](./p1/p1-09-plan-quality-score.md) |
| P1-10 | 专注块 / 缓冲块最小版本 | 竞争力特性 | 未完成 | [#82](https://gitea.sunhanwu.top/sunhanwu/TimeAssistant/issues/82) | [P1-10](./p1/p1-10-focus-and-buffer-blocks.md) |
| P1-11 | 后台作业审计与重试可见性 | 维护性 | 未完成 | [#83](https://gitea.sunhanwu.top/sunhanwu/TimeAssistant/issues/83) | [P1-11](./p1/p1-11-job-audit-and-retry-visibility.md) |
| P1-12 | 运维 Runbook 与故障处理手册 | 维护性 | 未完成 | [#84](https://gitea.sunhanwu.top/sunhanwu/TimeAssistant/issues/84) | [P1-12](./p1/p1-12-ops-runbook.md) |
| P1-13 | Webhook 与外部集成安全加固 | 安全性 | 未完成 | [#85](https://gitea.sunhanwu.top/sunhanwu/TimeAssistant/issues/85) | [P1-13](./p1/p1-13-webhook-and-integration-hardening.md) |
| P1-14 | 依赖、镜像与工作流供应链安全扫描 | 安全性 | 未完成 | [#86](https://gitea.sunhanwu.top/sunhanwu/TimeAssistant/issues/86) | [P1-14](./p1/p1-14-dependency-and-supply-chain-scanning.md) |
| P1-15 | 支持 HTTP 格式的 MCP 协议 | 架构演进 | 未完成 | [#98](https://gitea.sunhanwu.top/sunhanwu/TimeAssistant/issues/98) | [P1-15](./p1/p1-15-http-mcp-support.md) |
| P1-16 | 新用户规划偏好引导 | 竞争力特性 | 未完成 | [#116](https://gitea.sunhanwu.top/sunhanwu/TimeAssistant/issues/116) | [P1-16](./p1/p1-16-onboarding-planning-preferences.md) |
| P1-17 | 支持 MySQL 等常见数据库 | 架构演进 | 未完成 | [#137](https://gitea.sunhanwu.top/sunhanwu/TimeAssistant/issues/137) | [P1-17](./p1/p1-17-multi-database-support.md) |

## P2

| ID | 任务 | 类型 | 状态 | Issue | 文档 |
| --- | --- | --- | --- | --- | --- |
| P2-01 | 动态重排引擎 | 竞争力特性 | 未完成 | [#87](https://gitea.sunhanwu.top/sunhanwu/TimeAssistant/issues/87) | [P2-01](./p2/p2-01-dynamic-rescheduling.md) |
| P2-02 | 主动 AI 助手 | 竞争力特性 | 未完成 | [#88](https://gitea.sunhanwu.top/sunhanwu/TimeAssistant/issues/88) | [P2-02](./p2/p2-02-proactive-ai-assistant.md) |
| P2-03 | 个人执行画像 | 竞争力特性 | 未完成 | [#89](https://gitea.sunhanwu.top/sunhanwu/TimeAssistant/issues/89) | [P2-03](./p2/p2-03-execution-profile.md) |
| P2-04 | 实际耗时采集与估算校准 | 竞争力特性 | 未完成 | [#90](https://gitea.sunhanwu.top/sunhanwu/TimeAssistant/issues/90) | [P2-04](./p2/p2-04-actual-duration-and-calibration.md) |
| P2-05 | 多端快速入口 | 竞争力特性 | 未完成 | [#91](https://gitea.sunhanwu.top/sunhanwu/TimeAssistant/issues/91) | [P2-05](./p2/p2-05-multi-entry-capture.md) |
| P2-06 | Insights 页面 | 竞争力特性 | 未完成 | [#92](https://gitea.sunhanwu.top/sunhanwu/TimeAssistant/issues/92) | [P2-06](./p2/p2-06-insights-page.md) |
| P2-07 | 任务源与 AI 协同策略 | 竞争力特性 | 未完成 | [#93](https://gitea.sunhanwu.top/sunhanwu/TimeAssistant/issues/93) | [P2-07](./p2/p2-07-task-source-ai-strategy.md) |
| P2-08 | 多实例部署与作业安全 | 架构演进 | 未完成 | [#94](https://gitea.sunhanwu.top/sunhanwu/TimeAssistant/issues/94) | [P2-08](./p2/p2-08-multi-instance-safety.md) |
| P2-09 | 计划变更审计与回滚 | 竞争力特性 | 未完成 | [#95](https://gitea.sunhanwu.top/sunhanwu/TimeAssistant/issues/95) | [P2-09](./p2/p2-09-plan-audit-and-rollback.md) |
| P2-10 | 面向 AI 的规则引擎抽象 | 架构演进 | 未完成 | [#96](https://gitea.sunhanwu.top/sunhanwu/TimeAssistant/issues/96) | [P2-10](./p2/p2-10-planning-rule-engine.md) |
| P2-11 | 安全审计日志与异常行为检测 | 安全性 | 未完成 | [#97](https://gitea.sunhanwu.top/sunhanwu/TimeAssistant/issues/97) | [P2-11](./p2/p2-11-security-audit-and-anomaly-detection.md) |
| P2-12 | 浏览器扩展 MVP | 竞争力特性 | 未完成 | [#130](https://gitea.sunhanwu.top/sunhanwu/TimeAssistant/issues/130) | [P2-12](./p2/p2-12-browser-extension-mvp.md) |
