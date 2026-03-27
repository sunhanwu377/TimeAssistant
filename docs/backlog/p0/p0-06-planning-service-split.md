# P0-06 Planning 服务拆分

优先级：P0
状态：未完成
关联 Issue：[#62](https://gitea.sunhanwu.top/sunhanwu/TimeAssistant/issues/62)
任务类型：架构演进

## 目标

防止 `app/services/llm.py` 继续膨胀，给后续能力留出可维护边界。

## 范围

- 拆分周报、规划预案、学习上下文、LLM 客户端逻辑
- 保持现有 API 不变
- 补必要回归测试

## 验收标准

- `llm.py` 不再承载所有 AI 子职责
- 周报与规划逻辑可独立维护
- 现有接口行为保持兼容

## 依赖

- 无
