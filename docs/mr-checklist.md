# MR Checklist

更新时间：2026-04-01

本文档用于规范 TimeAssistant 在创建 MR 和合入 MR 前的必做检查项。后续 agent 提交 MR 时默认参考本文档执行。

## 适用范围

- 所有提交到 `main` 的功能、修复、重构、文档与发布类 MR
- 人工提交和 agent 提交都适用

## 创建 MR 前必做

### 代码与分支

- 确认当前分支基于最新 `main`
- 确认工作区干净，未误带无关改动
- 确认改动范围与 MR 标题一致，没有顺手夹带额外修改

### 自检与回归

- 后端测试全量通过：

```bash
uv sync --frozen && PYTHONPATH=. uv run pytest -q
```

- 前端测试全量通过：

```bash
cd frontend
npm test
```

- 前端构建通过：

```bash
cd frontend
npm run build
```

- 如果本次改动涉及接口、定时任务、任务源同步、通知或 AI 规划，需要自行做最小可用路径验证

### 文档与兼容性

- 如果接口有变更，同步更新 `docs/openapi.yaml` 和 Postman 集合
- 如果用户可见行为有变化，同步更新 README、开发文档或对应设计文档
- 如果涉及数据库结构、配置项、部署方式或发布方式变更，同步补充 `docs/`

### 提交质量

- 删除调试代码、临时日志、无用注释和本地路径
- 确认没有提交密钥、token、生产配置和隐私数据
- 自查命名、异常处理、边界条件和回归风险

## 创建 MR 时必填信息

- 变更目的
- 主要改动点
- 测试结果
- 风险点与回滚点
- 是否涉及数据结构、配置项、接口或发布流程调整

建议在 MR 描述中显式写明已执行：

- `uv sync --frozen && PYTHONPATH=. uv run pytest -q`
- `cd frontend && npm test`
- `cd frontend && npm run build`

## 合入前必做

- 再次确认 MR 已完成自测，且测试结果仍然有效
- 确认 reviewer 意见已处理，未遗留明确阻塞项
- 确认不存在冲突，必要时先 rebase 或 merge 最新 `main`
- 如果 rebase 或解决冲突后影响代码行为，需要重新跑前后端全量校验
- 确认发布相关改动已经补齐文档、版本说明和回滚说明
- 确认当前 MR 适合直接进入 `main`，不依赖未合入前置 MR

## 禁止直接合入的情况

- 未跑后端全量测试
- 未跑前端测试或前端构建
- 带有无关改动
- reviewer 明确提出阻塞问题但尚未处理
- 改了接口或配置却没有补文档
- 改了发布路径却没有补发布说明

## 推荐 MR 模板

```text
## 背景

## 改动

## 测试
- [x] uv sync --frozen && PYTHONPATH=. uv run pytest -q
- [x] cd frontend && npm test
- [x] cd frontend && npm run build

## 风险

## 回滚
```
