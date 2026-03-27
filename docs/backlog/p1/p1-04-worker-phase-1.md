# P1-04 Worker 化第一阶段

优先级：P1
状态：未完成
关联 Issue：[#76](https://gitea.sunhanwu.top/sunhanwu/TimeAssistant/issues/76)
任务类型：架构演进

## 目标

把高耗时后台任务从 Web 进程剥离。

## 范围

- 将周报生成、预案生成、任务源同步迁移到 Worker
- Scheduler 只负责触发，不直接执行业务
- 保持现有产品行为不变

## 验收标准

- Web 服务不直接执行高耗时 AI 作业
- Worker 可独立运行
- 任务执行失败可重试或记录失败状态

## 依赖

- `P0-06`
- `P0-07`
