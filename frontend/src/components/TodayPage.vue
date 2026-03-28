<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import AppRail from './AppRail.vue'
import AppMobileTopbar from './AppMobileTopbar.vue'

const apiBase = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, '')

const props = defineProps({
  user: { type: Object, default: null },
  token: { type: String, default: '' },
  allTasks: { type: Array, default: () => [] },
})

const emit = defineEmits(['navigate-home', 'open-planning', 'open-settings', 'open-task', 'tasks-changed', 'logout'])

const loading = ref(false)
const actionLoading = ref(false)
const message = ref('')
const error = ref('')
const selectedDate = ref(formatDateKey(new Date()))
const todayOverview = ref(null)

function formatDateKey(value) {
  const year = value.getFullYear()
  const month = String(value.getMonth() + 1).padStart(2, '0')
  const day = String(value.getDate()).padStart(2, '0')
  return `${year}-${month}-${day}`
}

function parseDateTime(value) {
  if (!value) {
    return null
  }
  const parsed = new Date(value)
  return Number.isNaN(parsed.getTime()) ? null : parsed
}

function formatDateTimeLabel(value) {
  const parsed = parseDateTime(value)
  if (!parsed) {
    return '未安排时间'
  }
  return new Intl.DateTimeFormat('zh-CN', {
    month: 'numeric',
    day: 'numeric',
    weekday: 'short',
    hour: '2-digit',
    minute: '2-digit',
  }).format(parsed)
}

function formatDateLabel(value) {
  const parsed = parseDateTime(`${value}T00:00:00`)
  if (!parsed) {
    return value || ''
  }
  return new Intl.DateTimeFormat('zh-CN', {
    month: 'numeric',
    day: 'numeric',
    weekday: 'long',
  }).format(parsed)
}

function formatDuration(value) {
  const minutes = Number(value || 0)
  if (!minutes || Number.isNaN(minutes) || minutes <= 0) {
    return '0 分钟'
  }
  if (minutes < 60) {
    return `${minutes} 分钟`
  }
  const hours = Math.floor(minutes / 60)
  const remainingMinutes = minutes % 60
  return remainingMinutes ? `${hours} 小时 ${remainingMinutes} 分钟` : `${hours} 小时`
}

async function request(path, options = {}) {
  const headers = {
    'Content-Type': 'application/json',
    ...(options.headers || {}),
  }
  if (props.token) {
    headers.Authorization = `Bearer ${props.token}`
  }
  const response = await fetch(`${apiBase}${path}`, { ...options, headers })
  const data = await response.json().catch(() => ({}))
  if (!response.ok) {
    throw new Error(data.message || 'Request failed')
  }
  return data
}

async function loadTodayOverview() {
  if (!props.token) {
    return
  }
  loading.value = true
  error.value = ''
  try {
    todayOverview.value = await request(`/api/tasks/today?date=${selectedDate.value}`)
  } catch (requestError) {
    error.value = requestError.message
  } finally {
    loading.value = false
  }
}

function shiftDate(offset) {
  const current = parseDateTime(`${selectedDate.value}T00:00:00`)
  if (!current) {
    return
  }
  current.setDate(current.getDate() + offset)
  selectedDate.value = formatDateKey(current)
}

function buildPostponeDueDate(task) {
  const dueDate = parseDateTime(task?.due_date)
  if (dueDate) {
    dueDate.setDate(dueDate.getDate() + 1)
    return dueDate
  }
  const startAt = parseDateTime(task?.start_at)
  if (startAt) {
    const estimatedMinutes = Number(task?.estimated_duration_minutes || 30)
    startAt.setDate(startAt.getDate() + 1)
    return new Date(startAt.getTime() + (estimatedMinutes * 60 * 1000))
  }
  const fallback = parseDateTime(`${selectedDate.value}T09:00:00`)
  fallback.setDate(fallback.getDate() + 1)
  return fallback
}

function toLocalDateTimeText(value) {
  const year = value.getFullYear()
  const month = String(value.getMonth() + 1).padStart(2, '0')
  const day = String(value.getDate()).padStart(2, '0')
  const hours = String(value.getHours()).padStart(2, '0')
  const minutes = String(value.getMinutes()).padStart(2, '0')
  const seconds = String(value.getSeconds()).padStart(2, '0')
  return `${year}-${month}-${day}T${hours}:${minutes}:${seconds}`
}

async function completeTask(task) {
  actionLoading.value = true
  message.value = ''
  error.value = ''
  try {
    await request(`/api/tasks/${task.id}/complete`, {
      method: 'POST',
      body: JSON.stringify({}),
    })
    message.value = '任务已完成'
    await loadTodayOverview()
    emit('tasks-changed')
  } catch (requestError) {
    error.value = requestError.message
  } finally {
    actionLoading.value = false
  }
}

async function postponeTask(task) {
  actionLoading.value = true
  message.value = ''
  error.value = ''
  try {
    await request(`/api/tasks/${task.id}/postpone`, {
      method: 'POST',
      body: JSON.stringify({
        due_date: toLocalDateTimeText(buildPostponeDueDate(task)),
      }),
    })
    message.value = '任务已顺延到明天'
    await loadTodayOverview()
    emit('tasks-changed')
  } catch (requestError) {
    error.value = requestError.message
  } finally {
    actionLoading.value = false
  }
}

async function respondProposal(action) {
  const proposalId = todayOverview.value?.pending_proposal?.id
  if (!proposalId) {
    return
  }
  actionLoading.value = true
  message.value = ''
  error.value = ''
  try {
    await request(`/api/llm/plan-proposals/${proposalId}/${action}`, {
      method: 'POST',
      body: JSON.stringify({}),
    })
    message.value = action === 'accept' ? '预案已接受' : '预案已拒绝'
    await loadTodayOverview()
    emit('tasks-changed')
  } catch (requestError) {
    error.value = requestError.message
  } finally {
    actionLoading.value = false
  }
}

const summaryCards = computed(() => {
  const summary = todayOverview.value?.summary || {}
  const capacity = todayOverview.value?.capacity || {}
  return [
    { label: '今日待做', value: String(summary.pending_task_count || 0), hint: `${summary.today_task_count || 0} 个在今天时间线上` },
    { label: '已完成', value: String(summary.completed_task_count || 0), hint: '按完成时间统计' },
    { label: '延续事项', value: String(summary.carryover_task_count || 0), hint: '来自之前未收口任务' },
    { label: '剩余容量', value: formatDuration(capacity.remaining_minutes || 0), hint: `已占用 ${formatDuration(capacity.occupied_minutes || 0)}` },
  ]
})

const pendingTasks = computed(() => todayOverview.value?.pending_tasks || [])
const completedTasks = computed(() => todayOverview.value?.completed_tasks || [])
const pendingProposal = computed(() => todayOverview.value?.pending_proposal || null)
const capacity = computed(() => todayOverview.value?.capacity || null)

watch(selectedDate, () => {
  loadTodayOverview()
})

watch(
  () => props.allTasks.map((item) => `${item.id}:${item.status}:${item.updated_at}:${item.start_at}:${item.due_date}`).join('|'),
  () => {
    loadTodayOverview()
  },
)

onMounted(() => {
  loadTodayOverview()
})
</script>

<template>
  <main class="today-workspace">
    <AppRail
      rail-class="today-rail"
      current-page="today"
      @navigate-home="emit('navigate-home')"
      @open-today="loadTodayOverview"
      @open-planning="emit('open-planning', pendingProposal?.id || '')"
      @open-settings="emit('open-settings')"
      @logout="emit('logout')"
    />

    <AppMobileTopbar
      current-page="today"
      title="Today"
      subtitle="今天该做什么"
      leading-label="任务"
      leading-icon="home-color"
      @leading-click="emit('navigate-home')"
      @navigate-home="emit('navigate-home')"
      @open-today="loadTodayOverview"
      @open-planning="emit('open-planning', pendingProposal?.id || '')"
      @open-settings="emit('open-settings')"
      @logout="emit('logout')"
    />

    <section class="today-content">
      <section class="today-hero">
        <div>
          <p class="today-eyebrow">高频入口</p>
          <h1>{{ formatDateLabel(todayOverview?.date || selectedDate) }}</h1>
          <p class="today-subtitle">把今天的执行、容量和待确认建议收拢到一个页面里。</p>
        </div>
        <div class="today-date-actions">
          <button type="button" class="ghost-button compact" @click="shiftDate(-1)">前一天</button>
          <button type="button" class="ghost-button compact" @click="selectedDate = formatDateKey(new Date())">回到今天</button>
          <button type="button" class="ghost-button compact" @click="shiftDate(1)">后一天</button>
        </div>
      </section>

      <p v-if="message" class="today-inline-message success">{{ message }}</p>
      <p v-if="error" class="today-inline-message error">{{ error }}</p>

      <section class="today-summary-grid">
        <article v-for="card in summaryCards" :key="card.label" class="today-summary-card">
          <span>{{ card.label }}</span>
          <strong>{{ card.value }}</strong>
          <small>{{ card.hint }}</small>
        </article>
      </section>

      <section class="today-main-grid">
        <div class="today-primary-column">
          <section class="today-panel">
            <div class="today-panel-head">
              <div>
                <p class="today-panel-label">今日执行</p>
                <h2>待做任务</h2>
              </div>
              <small>{{ pendingTasks.length }} 个任务</small>
            </div>
            <div v-if="loading" class="today-empty-state">正在加载 Today 视图...</div>
            <div v-else-if="!pendingTasks.length" class="today-empty-state">今天没有待做任务，可以去任务页继续整理。</div>
            <article v-for="task in pendingTasks" :key="task.id" class="today-task-card">
              <div class="today-task-main">
                <div class="today-task-title-row">
                  <strong>{{ task.title }}</strong>
                  <span v-if="task.is_pinned" class="today-chip warn">置顶</span>
                  <span v-if="task.is_overdue_carryover" class="today-chip danger">延续事项</span>
                  <span v-else class="today-chip">今日安排</span>
                </div>
                <p class="today-task-meta">
                  <span>{{ task.list_name || '未分组清单' }}</span>
                  <span>{{ formatDuration(task.estimated_duration_minutes) }}</span>
                  <span>{{ formatDateTimeLabel(task.start_at || task.due_date) }}</span>
                </p>
              </div>
              <div class="today-task-actions">
                <button type="button" class="primary-button compact" :disabled="actionLoading" @click="completeTask(task)">完成</button>
                <button type="button" class="ghost-button compact" :disabled="actionLoading" @click="postponeTask(task)">顺延</button>
                <button type="button" class="ghost-button compact" @click="emit('open-task', task)">详情</button>
              </div>
            </article>
          </section>

          <section class="today-panel">
            <div class="today-panel-head">
              <div>
                <p class="today-panel-label">回顾</p>
                <h2>今日已完成</h2>
              </div>
              <small>{{ completedTasks.length }} 个任务</small>
            </div>
            <div v-if="!completedTasks.length" class="today-empty-state">今天还没有完成记录，先从最重要的一项开始。</div>
            <article v-for="task in completedTasks" :key="task.id" class="today-task-card done">
              <div class="today-task-main">
                <div class="today-task-title-row">
                  <strong>{{ task.title }}</strong>
                  <span class="today-chip success">已完成</span>
                </div>
                <p class="today-task-meta">
                  <span>{{ task.list_name || '未分组清单' }}</span>
                  <span>{{ formatDuration(task.estimated_duration_minutes) }}</span>
                  <span>{{ formatDateTimeLabel(task.completed_at || task.due_date || task.start_at) }}</span>
                </p>
              </div>
              <div class="today-task-actions">
                <button type="button" class="ghost-button compact" @click="emit('open-task', task)">详情</button>
              </div>
            </article>
          </section>
        </div>

        <div class="today-side-column">
          <section class="today-panel">
            <div class="today-panel-head">
              <div>
                <p class="today-panel-label">容量</p>
                <h2>今日剩余空间</h2>
              </div>
            </div>
            <div class="today-capacity-hero">
              <strong>{{ formatDuration(capacity?.remaining_minutes || 0) }}</strong>
              <span>剩余</span>
            </div>
            <div class="today-capacity-metrics">
              <span>全天占用 {{ formatDuration(capacity?.occupied_minutes || 0) }}</span>
              <span>已排期 {{ capacity?.scheduled_task_count || 0 }} 项</span>
            </div>
            <div class="today-capacity-bars">
              <div v-for="segment in capacity?.time_windows || []" :key="`${segment.kind}-${segment.start}-${segment.end}`" class="today-capacity-row">
                <div class="today-capacity-label">
                  <strong>{{ segment.label }}</strong>
                  <small>{{ segment.start }} - {{ segment.end }}</small>
                </div>
                <div class="today-capacity-track">
                  <span class="today-capacity-fill" :style="{ width: `${Math.min(100, Math.max(6, Math.round((Number(segment.occupied_minutes || 0) / Math.max(1, Number(segment.duration_minutes || 1))) * 100)))}%` }"></span>
                </div>
                <small>{{ formatDuration(segment.occupied_minutes) }}</small>
              </div>
            </div>
          </section>

          <section class="today-panel proposal-panel">
            <div class="today-panel-head">
              <div>
                <p class="today-panel-label">待确认建议</p>
                <h2>{{ pendingProposal ? pendingProposal.title : '暂无待确认预案' }}</h2>
              </div>
              <small v-if="pendingProposal">{{ pendingProposal.pending_suggestion_count }} 条建议待处理</small>
            </div>
            <template v-if="pendingProposal">
              <p class="today-proposal-summary">{{ pendingProposal.summary || '最新规划预案已经生成，可以在这里快速确认。' }}</p>
              <div class="today-proposal-list">
                <article v-for="suggestion in pendingProposal.today_suggestions || []" :key="suggestion.id" class="today-proposal-item">
                  <strong>{{ suggestion.task_title }}</strong>
                  <small>{{ suggestion.list_name || '未分组清单' }}</small>
                  <small>{{ formatDateTimeLabel(suggestion.proposed_start_at || suggestion.proposed_due_date) }}</small>
                </article>
              </div>
              <div class="today-task-actions">
                <button type="button" class="primary-button compact" :disabled="actionLoading" @click="respondProposal('accept')">接受</button>
                <button type="button" class="ghost-button compact" :disabled="actionLoading" @click="respondProposal('reject')">拒绝</button>
                <button type="button" class="ghost-button compact" @click="emit('open-planning', pendingProposal.id)">打开规划页</button>
              </div>
            </template>
            <div v-else class="today-empty-state">当前没有待确认预案，今天的安排已经比较明确。</div>
          </section>
        </div>
      </section>
    </section>
  </main>
</template>

<style scoped>
.today-workspace {
  min-height: 100vh;
  display: grid;
  grid-template-columns: 88px minmax(0, 1fr);
  background:
    radial-gradient(circle at top right, rgba(255, 214, 122, 0.26), transparent 28%),
    linear-gradient(180deg, #fffdfa 0%, #f6f8fc 100%);
}

.today-content {
  padding: 32px;
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.today-hero,
.today-summary-grid,
.today-main-grid {
  width: min(1200px, 100%);
}

.today-hero {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 16px;
}

.today-eyebrow {
  margin: 0 0 8px;
  font-size: 12px;
  letter-spacing: 0.16em;
  text-transform: uppercase;
  color: #b45309;
}

.today-hero h1,
.today-panel-head h2 {
  margin: 0;
}

.today-subtitle,
.today-proposal-summary,
.today-empty-state,
.today-task-meta {
  margin: 0;
  color: #5b6475;
}

.today-date-actions,
.today-task-actions {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
}

.today-inline-message {
  width: min(1200px, 100%);
  margin: 0;
  padding: 12px 14px;
  border-radius: 14px;
}

.today-inline-message.success {
  background: rgba(23, 127, 83, 0.12);
  color: #166534;
}

.today-inline-message.error {
  background: rgba(185, 28, 28, 0.12);
  color: #b91c1c;
}

.today-summary-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 14px;
}

.today-summary-card,
.today-panel {
  background: rgba(255, 255, 255, 0.86);
  border: 1px solid rgba(216, 223, 235, 0.9);
  border-radius: 24px;
  box-shadow: 0 18px 40px rgba(15, 23, 42, 0.06);
}

.today-summary-card {
  padding: 18px 20px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.today-summary-card span,
.today-panel-label {
  font-size: 13px;
  color: #7c8698;
}

.today-summary-card strong {
  font-size: 24px;
  color: #172033;
}

.today-main-grid {
  display: grid;
  grid-template-columns: minmax(0, 1.7fr) minmax(320px, 0.95fr);
  gap: 18px;
}

.today-primary-column,
.today-side-column {
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.today-panel {
  padding: 22px;
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.today-panel-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}

.today-task-card,
.today-proposal-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  padding: 16px 18px;
  border-radius: 18px;
  background: #f8fafc;
  border: 1px solid #e4e9f4;
}

.today-task-card.done {
  background: #f2f9f4;
}

.today-task-main {
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.today-task-title-row {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.today-task-title-row strong,
.today-proposal-item strong {
  color: #172033;
}

.today-task-meta {
  display: flex;
  gap: 12px;
  flex-wrap: wrap;
  font-size: 13px;
}

.today-chip {
  display: inline-flex;
  align-items: center;
  padding: 4px 10px;
  border-radius: 999px;
  background: #eef2ff;
  color: #3650cf;
  font-size: 12px;
}

.today-chip.warn {
  background: #fff3cd;
  color: #b45309;
}

.today-chip.danger {
  background: #fee2e2;
  color: #b91c1c;
}

.today-chip.success {
  background: #dcfce7;
  color: #166534;
}

.today-capacity-hero {
  display: flex;
  align-items: baseline;
  gap: 10px;
}

.today-capacity-hero strong {
  font-size: 30px;
  color: #172033;
}

.today-capacity-metrics,
.today-proposal-list,
.today-capacity-bars {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.today-capacity-metrics {
  font-size: 13px;
  color: #5b6475;
}

.today-capacity-row {
  display: grid;
  grid-template-columns: minmax(0, 120px) minmax(0, 1fr) auto;
  gap: 12px;
  align-items: center;
}

.today-capacity-label {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.today-capacity-track {
  height: 10px;
  border-radius: 999px;
  background: #e8edf6;
  overflow: hidden;
}

.today-capacity-fill {
  display: block;
  height: 100%;
  border-radius: inherit;
  background: linear-gradient(90deg, #f59e0b 0%, #ea580c 100%);
}

.today-proposal-item {
  align-items: flex-start;
  flex-direction: column;
}

@media (max-width: 1024px) {
  .today-workspace {
    grid-template-columns: 1fr;
  }

  .today-content {
    padding: 88px 18px 24px;
  }

  .today-summary-grid,
  .today-main-grid {
    grid-template-columns: 1fr;
  }

  .today-hero {
    flex-direction: column;
    align-items: flex-start;
  }
}

@media (max-width: 720px) {
  .today-panel,
  .today-summary-card {
    border-radius: 20px;
  }

  .today-task-card,
  .today-capacity-row {
    grid-template-columns: 1fr;
  }

  .today-task-card {
    align-items: flex-start;
    flex-direction: column;
  }
}
</style>
