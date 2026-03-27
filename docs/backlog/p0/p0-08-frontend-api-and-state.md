# P0-08 前端 API 层与状态层基础整理

优先级：P0
状态：未完成
关联 Issue：[#64](https://gitea.sunhanwu.top/sunhanwu/TimeAssistant/issues/64)
任务类型：架构演进

## 目标

在 Today、Goals、Insights 等页面增加前，先降低前端继续堆积在 `App.vue` 的风险。

## 范围

- 抽出统一 API 请求层
- 抽出任务、规划、设置等基础状态模块
- 保持 UI 行为不变

## 验收标准

- 页面组件不再直接重复实现请求细节
- 常用数据状态可复用
- 不引入明显行为回归

## 依赖

- 无
