# P1-17 支持 MySQL 等常见数据库

优先级：P1
状态：未完成
关联 Issue：[#137](https://gitea.sunhanwu.top/sunhanwu/TimeAssistant/issues/137)
任务类型：架构演进

## 目标

让 TimeAssistant 在保留 SQLite 开箱即用体验的同时，支持 MySQL 等常见数据库用于生产部署。

## 范围

- 明确数据库方言抽象与连接配置规范（优先支持 SQLite、MySQL，可扩展到 PostgreSQL）
- 完成 SQLAlchemy 连接层改造，支持通过环境变量切换数据库引擎
- 校验核心数据模型与迁移脚本在 MySQL 下可正常执行
- 补充本地开发与部署文档（示例配置、驱动依赖、常见错误排查）

## 验收标准

- 在不改业务代码的前提下，可通过配置切换 SQLite 与 MySQL
- 核心能力（任务管理、规划生成、统计查询）在 MySQL 环境可用且通过测试
- 迁移脚本在 MySQL 环境可执行，初始化与升级流程可复现
- 文档中明确各数据库支持范围、限制与推荐场景

## 依赖

- `P0-07`
- `P0-13`
