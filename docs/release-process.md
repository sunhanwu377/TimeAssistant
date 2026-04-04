# Release Process

更新时间：2026-04-05

## 结论

本项目后续建议采用：

- **版本号文件** 作为代码中的单一版本来源
- **annotated git tag** 作为“正式发布”的触发器

具体到 TimeAssistant：

- 代码版本单一来源：`app/core/version.py`
- 发布触发方式：推送形如 `vX.Y.Z` 的 tag
- Gitea Actions 部署：仅在推送版本 tag 时触发

这比“只改版本号文件”或“只打 tag”都更稳。

## 为什么不建议只改版本号文件

只改版本号文件的问题是：

- 不能明确表示“这一提交已经正式发布”
- CI/CD 很难区分普通版本调整和真正上线发布
- 回溯线上版本时不如 tag 直观

也就是说，修改版本号只是“准备发布”，不是“完成发布”。

## 为什么不建议只打 tag

只打 tag 的问题是：

- 代码内部展示版本、健康检查版本、README 版本可能不一致
- 用户和运维看到的版本号会漂移
- 代码与发布标记无法形成稳定对应关系

所以 tag 只能表示“发布边界”，不能代替代码中的版本来源。

## 推荐做法

推荐使用下面这套组合：

1. 先更新代码里的版本号。
2. 提交版本变更。
3. 在该提交上创建 annotated tag。
4. 推送 tag。
5. 由 Gitea Actions 因 tag push 自动部署。

这是大多数开源项目更接近的做法：

- 代码里保留可读取的版本号
- 用 tag 标记正式 release
- 发布流水线以 tag 为准触发

## 为什么这是本项目的最佳方案

对 TimeAssistant 来说，这套方式最合适，原因有三点：

### 1. 当前项目已经有明确版本号入口

当前版本在：

- `app/core/version.py`
- `README.md`
- `docs/development.md`

其中真正适合作为单一来源的是 `app/core/version.py`，因为运行时配置已经从这里读取 `APP_VERSION`。

### 2. 当前部署动作不应绑定普通分支提交

部署工作流如果跟随分支 push 触发，会有几个问题：

- 日常开发提交也可能触发部署
- 文档、重构、测试提交不该上线
- 发布动作和开发动作没有清晰边界

改成版本 tag 触发后，部署语义会清晰很多。

### 3. tag 是天然的发布审计点

后续排查线上版本时，只需要看：

- 当前运行版本号
- 对应 git tag
- 对应发布提交

三者关系会非常明确。

## 当前已落地的规则

当前仓库已经调整为：

- `.gitea/workflows/docker-deploy.yml` 只在 `v*.*.*` tag push 时触发
- workflow 会校验 tag 和 `app/core/version.py` 中的版本号必须一致
- `.github/workflows/docker-deploy.yml` 也同步保持一致，避免镜像仓库规则漂移

这意味着：

- 推 `main` 或其他分支提交，不会触发部署
- 只有 `v1.6.9` 这种版本 tag 推送时才会触发部署
- 如果 tag 和代码版本不一致，工作流会直接失败

## 标准发布步骤

### 0. 前置检查：确保所有测试通过

```bash
python -m pytest tests/ -v --tb=short
```

测试不通过则不允许发布。

### 1. 更新版本号

使用脚本：

```bash
./scripts/release_version.sh 1.6.9
```

这个脚本会更新：

- `app/core/version.py`
- `README.md`
- `docs/development.md`

> **注意：** `app/mcp/server.py` 中的 `SERVER_INFO` 已改为引用 `app.core.version.APP_VERSION`，
> 不再需要手动同步版本号。如果未来发现其他文件存在硬编码版本号，应一并改为引用 `APP_VERSION`。

### 2. 提交版本变更

```bash
git add app/core/version.py README.md docs/development.md
git commit -m "Release v1.6.9"
```

### 3. 创建 annotated tag

```bash
git tag -a v1.6.9 -m "Release v1.6.9"
```

建议使用 **annotated tag**，不要只用 lightweight tag。

原因：

- annotated tag 带有作者、时间和说明
- 更适合作为正式发布记录
- 后续审计和查看发布历史更清晰

### 4. 推送分支和 tag

```bash
git push origin <branch>
git push origin v1.6.9
```

推送 tag 后，Gitea Actions 会自动触发部署。

### 5. 创建 Gitea Release

> **此步骤容易遗漏！** 推送 tag 只会触发 Gitea Actions 部署，不会自动创建 Gitea Release 页面。

推送 tag 后，需要在 Gitea 上创建对应的 Release，用于：

- 在仓库 Releases 页面展示版本说明
- 提供版本变更记录（changelog）
- 作为对外发布的正式记录

#### 方式一：通过 Gitea Web 界面

1. 访问仓库页面 → **Releases** → **Draft a new release**
2. 选择刚推送的 tag（如 `v1.6.9`）
3. 填写 Release title（如 `v1.6.9`）
4. 填写 Release 内容（参考下方模板）
5. 点击 **Publish Release**

#### 方式二：通过 Gitea API

```bash
curl -X POST "https://gitea.example.com/api/v1/repos/<owner>/<repo>/releases" \
  -H "Authorization: token <your_token>" \
  -H "Content-Type: application/json" \
  -d '{
    "tag_name": "v1.6.9",
    "target_commitish": "main",
    "name": "v1.6.9",
    "body": "版本说明内容",
    "draft": false,
    "prerelease": false
  }'
```

#### Release 内容模板

```markdown
# Release v1.6.9

> 发布日期：YYYY-MM-DD
> 类型：PATCH / MINOR / MAJOR

## 修复

- 修复项 1
- 修复项 2

## 新增功能

- 新功能 1

## 改进

- 改进项 1

## 兼容性

- 向后兼容 vX.Y.Z
- 无破坏性变更
```

#### 如何生成 Release 内容

```bash
# 查看上一个版本以来的所有提交
git log --oneline <上一个tag>..HEAD

# 例如
git log --oneline v1.6.8..v1.6.9
```

根据提交内容归类为"修复"、"新增功能"、"改进"等章节。

## 版本号建议

建议使用语义化版本：

- `MAJOR.MINOR.PATCH`

推荐约定：

- `MAJOR`：不兼容变更
- `MINOR`：新增能力，兼容旧版本
- `PATCH`：修复与小改进

例如：

- `1.6.8 -> 1.6.9`：修复、文档、稳定性增强
- `1.6.8 -> 1.7.0`：新增 Today 页、预计时长等功能
- `1.6.8 -> 2.0.0`：架构或接口存在不兼容调整

## 不建议的发布方式

不建议：

- 只改 README 中的版本
- 只改 `app/core/version.py` 但不打 tag
- 直接在任意提交上打 tag，但不更新代码版本
- 用分支 push 自动部署正式环境
- 推送 tag 后忘记创建 Gitea Release

这些方式都会让“代码版本、运行版本、发布记录”之间出现漂移。

## 发布检查清单

每次发布前逐项确认：

- [ ] 所有单元测试通过（`python -m pytest tests/`）
- [ ] 版本号已更新（`./scripts/release_version.sh <version>`）
- [ ] 版本变更已提交
- [ ] annotated tag 已创建（`git tag -a v<version>`）
- [ ] 分支和 tag 已推送到远程（`git push origin main && git push origin v<version>`）
- [ ] Gitea Actions 部署已触发（检查 Actions 页面）
- [ ] **Gitea Release 已创建**（检查 Releases 页面）
- [ ] Release 内容已填写（版本号、日期、变更说明）
