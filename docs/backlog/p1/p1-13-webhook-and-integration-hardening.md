# P1-13 Webhook 与外部集成安全加固

优先级：P1
状态：未完成
关联 Issue：[#85](https://gitea.sunhanwu.top/sunhanwu/TimeAssistant/issues/85)
任务类型：安全性

## 目标

在任务源、通知和 webhook 增加更多后，统一外部集成的安全边界。

## 范围

- 统一 webhook 验签或 token 校验
- 收敛外部地址校验规则
- 对第三方凭据配置增加更严格的校验

## 验收标准

- 关键 webhook 具备统一校验机制
- 外部集成配置不安全时会被拒绝
- 集成安全规则形成统一实现或复用模块

## 依赖

- `P0-15`
- `P0-16`
