# UI 调色与交互整体升级 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 在桌面优先前提下，完成全站视觉规范统一，并按优先级升级 Tasks/Today/Planning 页面交互，落实“少渐变、少大框、无边框列表优先”。

**Architecture:** 先建立全局 design tokens 与基础组件状态，再分阶段重构页面结构与交互反馈。通过 `frontend/src/style.css` 提供全局语义变量，通过页面组件内 class 调整落地行为，确保统一风格和低风险演进。

**Tech Stack:** Vue 3（SFC）、Vite、原生 CSS

---

### Task 1: 建立全站视觉 Token（P0）

**Files:**
- Modify: `frontend/src/style.css`
- Test: `frontend/src/style.css`（人工检查变量覆盖范围）

- [ ] **Step 1: 写一个失败检查清单（变量缺失即失败）**

```text
检查项：
1) 是否存在 color/spacing/radius/shadow/motion 五类 token
2) 是否新增语义 token（surface/subtle/border-muted/interactive-active）
3) 是否删除或弱化大渐变 token 依赖
预期：当前至少 1 项不满足
```

- [ ] **Step 2: 手动验证现状以确认失败**

Run: `grep -n "--brand\|linear-gradient\|shadow" frontend/src/style.css`
Expected: 看到大面积渐变和旧 token 结构，未形成完整语义层。

- [ ] **Step 3: 最小实现 token 重构**

```css
/* 在 :root 中新增语义层 */
--surface-base: #f5f6f8;
--surface-elevated: #ffffff;
--surface-subtle: #f8f9fb;
--border-muted: #e7e9ee;
--text-primary: #16181d;
--text-secondary: #5a6170;
--interactive-primary: #3f5ef0;
--interactive-primary-hover: #3653df;
--state-success: #1f8a55;
--state-warning: #b7791f;
--state-danger: #c23d35;
--radius-sm: 6px;
--radius-md: 8px;
--motion-fast: 120ms;
--motion-normal: 180ms;
```

- [ ] **Step 4: 复跑检查确认通过**

Run: `grep -n "surface-base\|radius-sm\|motion-fast" frontend/src/style.css`
Expected: PASS，能检索到新增语义变量。

- [ ] **Step 5: Commit**

```bash
git add frontend/src/style.css
git commit -m "feat(ui): introduce semantic design tokens for low-chrome style"
```

### Task 2: 统一基础组件状态（P0）

**Files:**
- Modify: `frontend/src/style.css`
- Test: `frontend/src/App.vue`（启动后人工验证）

- [ ] **Step 1: 写失败检查（状态不一致即失败）**

```text
检查项：
1) primary/ghost/danger 按钮是否统一 hover/focus/disabled
2) input/select/textarea focus ring 是否一致
3) toast/message 反馈样式是否统一
```

- [ ] **Step 2: 启动前端确认失败表现**

Run: `npm run dev --prefix frontend`
Expected: 不同页面按钮和输入框存在视觉差异。

- [ ] **Step 3: 最小实现统一状态样式**

```css
.primary-button,
.ghost-button,
.danger-button {
  border-radius: var(--radius-md);
  transition: background var(--motion-normal) ease, color var(--motion-fast) ease;
}

input:focus,
textarea:focus,
select:focus {
  outline: none;
  border-color: color-mix(in srgb, var(--interactive-primary) 45%, white);
  box-shadow: 0 0 0 3px color-mix(in srgb, var(--interactive-primary) 16%, white);
}
```

- [ ] **Step 4: 本地验证通过**

Run: `npm run build --prefix frontend`
Expected: PASS，构建成功。

- [ ] **Step 5: Commit**

```bash
git add frontend/src/style.css
git commit -m "feat(ui): normalize control states and feedback styles"
```

### Task 3: Tasks 页面无边框列表重构（P1）

**Files:**
- Modify: `frontend/src/components/TasksPage.vue`
- Modify: `frontend/src/style.css`
- Test: `frontend/src/components/TasksPage.vue`（人工操作验证）

- [ ] **Step 1: 写失败检查（结构未收敛即失败）**

```text
检查项：
1) 列表行是否仍依赖大卡片容器
2) 信息顺序是否统一为 状态>标题>时间>标签>动作
3) 详情面板是否拆为 摘要/时间计划/执行设置
```

- [ ] **Step 2: 手动验证当前失败点**

Run: `npm run dev --prefix frontend`
Expected: 任务列表和详情区仍存在旧结构/旧层级问题。

- [ ] **Step 3: 最小实现结构重排**

```vue
<!-- TasksPage.vue: 任务行结构示意 -->
<div class="task-row">
  <div class="task-row-status" />
  <div class="task-row-title" />
  <div class="task-row-time" />
  <div class="task-row-tags" />
  <div class="task-row-actions" />
</div>
```

```css
.task-row {
  display: grid;
  grid-template-columns: 24px minmax(0, 1fr) 140px 160px auto;
  align-items: center;
  border-bottom: 1px solid var(--border-muted);
  background: transparent;
}
```

- [ ] **Step 4: 验证交互通过**

Run: `npm run build --prefix frontend`
Expected: PASS，且任务行 hover 只显示次要动作。

- [ ] **Step 5: Commit**

```bash
git add frontend/src/components/TasksPage.vue frontend/src/style.css
git commit -m "feat(tasks): switch to borderless task list hierarchy"
```

### Task 4: Today 页面时间轴与未规划池联动增强（P1）

**Files:**
- Modify: `frontend/src/components/TodayPage.vue`
- Modify: `frontend/src/style.css`
- Test: `frontend/src/components/TodayPage.vue`（拖拽与提示验证）

- [ ] **Step 1: 写失败检查（拖拽反馈不足即失败）**

```text
检查项：
1) 拖拽中是否显示吸附线
2) 冲突区是否可视化提示
3) 落位后是否统一 toast 反馈
```

- [ ] **Step 2: 运行并复现失败**

Run: `npm run dev --prefix frontend`
Expected: 拖拽反馈粒度不足或不一致。

- [ ] **Step 3: 最小实现拖拽反馈层**

```css
.timeline-drop-guide { border-top: 1px dashed var(--interactive-primary); }
.timeline-conflict-zone { background: color-mix(in srgb, var(--state-danger) 10%, transparent); }
.task-pool-item { border-bottom: 1px solid var(--border-muted); }
```

```js
// TodayPage.vue: 落位后统一反馈
showToast({ type: 'success', text: '已加入今日时间轴' })
```

- [ ] **Step 4: 验证通过**

Run: `npm run build --prefix frontend`
Expected: PASS。

- [ ] **Step 5: Commit**

```bash
git add frontend/src/components/TodayPage.vue frontend/src/style.css
git commit -m "feat(today): improve timeline drag feedback and unscheduled pool flow"
```

### Task 5: Planning 页面决策优先改造（P2）

**Files:**
- Modify: `frontend/src/components/PlanningPage.vue`
- Modify: `frontend/src/style.css`
- Test: `frontend/src/components/PlanningPage.vue`（人工流程验证）

- [ ] **Step 1: 写失败检查（解释先于决策即失败）**

```text
检查项：
1) 建议项是否先展示动作按钮
2) 是否支持内联展开解释
3) 是否提供提案关键指标对比
```

- [ ] **Step 2: 运行并确认失败**

Run: `npm run dev --prefix frontend`
Expected: 建议卡仍偏大块解释文案。

- [ ] **Step 3: 最小实现决策优先结构**

```vue
<li class="planning-suggestion-item">
  <div class="suggestion-actions">
    <button class="ghost-button">采纳</button>
    <button class="ghost-button">部分采纳</button>
    <button class="ghost-button">忽略</button>
  </div>
  <details>
    <summary>影响范围与原因</summary>
  </details>
</li>
```

- [ ] **Step 4: 构建验证通过**

Run: `npm run build --prefix frontend`
Expected: PASS。

- [ ] **Step 5: Commit**

```bash
git add frontend/src/components/PlanningPage.vue frontend/src/style.css
git commit -m "feat(planning): switch to decision-first suggestion interactions"
```

### Task 6: 回归验证与文档同步

**Files:**
- Modify: `docs/superpowers/specs/2026-04-08-ui-color-interaction-upgrade-design.md`
- Modify: `docs/releases/v1.8.4.md`（若该版本发布）

- [ ] **Step 1: 汇总回归检查清单**

```text
1) 任务创建/编辑/改期/完成路径
2) Today 拖拽排程与冲突反馈
3) Planning 采纳链路
4) 桌面主断点可用性
```

- [ ] **Step 2: 运行测试和构建**

Run: `npm test --prefix frontend`
Expected: PASS。

Run: `npm run build --prefix frontend`
Expected: PASS。

- [ ] **Step 3: 文档更新最小实现**

```markdown
在设计文档补充“已落地项”与“未落地项”，并在 release note 记录 UX 变更。
```

- [ ] **Step 4: 最终验证**

Run: `git status`
Expected: 仅包含本次改动文件。

- [ ] **Step 5: Commit**

```bash
git add docs/superpowers/specs/2026-04-08-ui-color-interaction-upgrade-design.md docs/releases/v1.8.4.md
git commit -m "docs: sync ui upgrade progress and release notes"
```
