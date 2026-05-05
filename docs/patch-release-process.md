# Patch Release Process

更新时间：2026-04-01

本文档用于规范 TimeAssistant 补丁版本发布流程，例如 `1.6.16 -> 1.6.17`。后续 agent 发布补丁版本时默认参考本文档执行。

## 适用范围

- 语义化版本中的 `PATCH` 发布
- 以修复、稳定性增强、测试补强、文档修正为主的版本

## 发布前检查

- 在 `main` 分支执行发布
- 工作区必须干净
- 先拉取最新代码，确保本地 `main` 与远端一致
- 先完成前后端全量校验

推荐执行：

```bash
git checkout main
git pull --ff-only origin main
uv sync --frozen && PYTHONPATH=. uv run pytest -q
cd frontend && npm test
cd frontend && npm run build
```

## 标准发布步骤

### 1. 使用本地脚本修改版本号

```bash
./scripts/release_version.sh 1.6.17
```

该脚本当前会同步更新：

- `app/core/version.py`
- `README.md`
- `docs/development.md`

### 2. 补充本次版本说明

新增 release notes：

```text
docs/releases/v1.6.17.md
```

建议至少包含：

- 发布日期
- 对比版本
- 版本摘要
- 本次纳入的主要 MR / issue
- 升级与验证说明

### 3. 提交发布变更

```bash
git add app/core/version.py README.md docs/development.md docs/releases/v1.6.17.md
git commit -m "Release v1.6.17"
```

如果本次同时补了发布文档，也一并提交。

### 4. 创建 annotated tag

```bash
git tag -a v1.6.17 -m "Release v1.6.17"
```

必须使用 annotated tag，不使用 lightweight tag。

### 5. 推送分支和 tag

```bash
git push origin main
git push origin v1.6.17
```

推送 tag 后，Gitea Actions 会按 `.gitea/workflows/docker-deploy.yml` 自动执行部署。

### 6. 发布 Gitea 补丁版本

在 Gitea 创建对应 release，关联：

- tag：`v1.6.17`
- title：`v1.6.17`
- body：可直接使用 `docs/releases/v1.6.17.md` 的摘要内容

### 7. 发布后验证

- 确认 Gitea Actions 发布任务成功
- 确认运行中的版本号与 tag 一致
- 至少做一次核心路径冒烟验证：
  - 页面可访问
  - 登录正常
  - 任务列表可加载
  - 基本创建任务正常

## 失败处理

- 如果版本号已经提交但未打 tag，修正后重新提交
- 如果 tag 已创建但未推送，可删除本地 tag 后重建
- 如果 tag 已推送但内容错误，优先新增下一个补丁版本，不直接覆盖正式发布 tag

## 禁止操作

- 不要跳过前后端全量校验
- 不要只改 README 版本号
- 不要只打 tag 不改代码版本
- 不要在未合入 `main` 的功能分支上直接发布正式补丁
- 不要复用或强推已对外可见的正式版本 tag
