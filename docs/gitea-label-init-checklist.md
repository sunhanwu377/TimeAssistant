# Gitea 标签初始化清单

更新时间：2026-04-08

本文档用于一次性初始化 `type/*`、`status/*`、`priority/*` 等流程标签。

## 方式一：脚本初始化（推荐）

脚本路径：`scripts/init_gitea_labels.sh`

### 1. 准备环境变量

```bash
export GITEA_BASE_URL="https://gitea.sunhanwu.top"
export GITEA_TOKEN="<your_token>"
export GITEA_OWNER="sunhanwu"
export GITEA_REPO="TimeAssistant"
```

### 2. 执行脚本

```bash
./scripts/init_gitea_labels.sh
```

### 3. 期望结果

- 已存在标签显示 `skip: <label>`
- 新创建标签显示 `create: <label>`
- 最后输出 `Done.`

## 方式二：手动检查清单

初始化后请在仓库 Labels 页面确认以下标签存在。

### 类型

- `type/requirement`
- `type/design`
- `type/task`
- `type/bug`
- `type/release`

### 状态

- `status/triage`
- `status/design`
- `status/dev`
- `status/code-review`
- `status/testing`
- `status/released`
- `status/blocked`

### 优先级

- `priority/P0`
- `priority/P1`
- `priority/P2`
- `priority/P3`

### 严重级别

- `severity/S0`
- `severity/S1`
- `severity/S2`
- `severity/S3`

### 其他

- `kind/hotfix`
- `kind/refactor`
- `risk/high`
- `risk/low`
