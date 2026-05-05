<script setup>
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import AuthPage from './components/AuthPage.vue'
import AppIcon from './components/AppIcon.vue'
import OnboardingWizard from './components/OnboardingWizard.vue'
import PlanningPage from './components/PlanningPage.vue'
import SettingsPage from './components/SettingsPage.vue'
import TodayPage from './components/TodayPage.vue'
import TasksPage from './components/TasksPage.vue'
import { normalizeLoggedOutUrl } from './utils/appUrl.js'
import { pickDefaultListId } from './utils/listSelection.js'

const apiBase = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, '')

const auth = reactive({
  token: localStorage.getItem('time_assistant_token') || '',
  user: JSON.parse(localStorage.getItem('time_assistant_user') || 'null'),
})

const loginForm = reactive({
  email: '',
  password: '',
})

const forgotForm = reactive({
  email: '',
})

const resetForm = reactive({
  token: '',
  new_password: '',
  confirm_password: '',
})

const registerForm = reactive({
  username: '',
  email: '',
  password: '',
})

function readRouteStateFromLocation() {
  const searchParams = new URLSearchParams(window.location.search)
  const pathname = String(window.location.pathname || '/').replace(/\/+$/, '') || '/'
  const segments = pathname.split('/').filter(Boolean)
  const taskView = ['list', 'quadrant', 'calendar'].includes(searchParams.get('task_view'))
    ? searchParams.get('task_view')
    : 'list'
  const calendarMode = ['log', 'month', 'week', 'three-day', 'day'].includes(searchParams.get('calendar_mode'))
    ? searchParams.get('calendar_mode')
    : 'log'
  const taskScope = ['all', 'list', 'group', 'tag', 'completed'].includes(searchParams.get('scope'))
    ? searchParams.get('scope')
    : ''
  const hasExplicitTaskState = ['task_view', 'calendar_mode', 'scope', 'list', 'group', 'tag', 'task'].some((key) => searchParams.has(key))
  if (!segments.length) {
    return {
      page: 'tasks',
      proposalId: '',
      planningView: 'plans',
      weeklyReportId: '',
      settingsSection: 'task-sources',
      taskView,
      calendarMode,
      taskScope,
      selectedListId: searchParams.get('list') || '',
      selectedGroupId: searchParams.get('group') || '',
      selectedTag: searchParams.get('tag') || '',
      selectedTaskId: searchParams.get('task') || null,
      showCompleted: taskScope === 'completed' || searchParams.get('completed') === '1',
      hasExplicitTaskState,
    }
  }
  if (segments[0] === 'settings') {
    return {
      page: 'settings',
      proposalId: '',
      planningView: 'plans',
      weeklyReportId: '',
      settingsSection: searchParams.get('section') || 'task-sources',
      taskView: 'list',
      calendarMode: 'log',
      taskScope: '',
      selectedListId: '',
      selectedGroupId: '',
      selectedTag: '',
      selectedTaskId: null,
      showCompleted: false,
      hasExplicitTaskState: false,
    }
  }
  if (segments[0] === 'today') {
    return {
      page: 'today',
      proposalId: '',
      planningView: 'plans',
      weeklyReportId: '',
      settingsSection: 'task-sources',
      taskView: 'list',
      calendarMode: 'log',
      taskScope: '',
      selectedListId: '',
      selectedGroupId: '',
      selectedTag: '',
      selectedTaskId: null,
      showCompleted: false,
      hasExplicitTaskState: false,
    }
  }
  if (segments[0] === 'planning') {
    const planningView = ['plans', 'goals', 'weekly'].includes(searchParams.get('view'))
      ? searchParams.get('view')
      : 'plans'
    return {
      page: 'planning',
      proposalId: searchParams.get('proposal') || segments[1] || '',
      planningView,
      weeklyReportId: searchParams.get('report') || '',
      settingsSection: 'task-sources',
      taskView: 'list',
      calendarMode: 'log',
      taskScope: '',
      selectedListId: '',
      selectedGroupId: '',
      selectedTag: '',
      selectedTaskId: null,
      showCompleted: false,
      hasExplicitTaskState: false,
    }
  }
  return {
    page: 'tasks',
    proposalId: '',
    planningView: 'plans',
    weeklyReportId: '',
    settingsSection: 'task-sources',
    taskView,
    calendarMode,
    taskScope,
    selectedListId: searchParams.get('list') || '',
    selectedGroupId: searchParams.get('group') || '',
    selectedTag: searchParams.get('tag') || '',
    selectedTaskId: searchParams.get('task') || null,
    showCompleted: taskScope === 'completed' || searchParams.get('completed') === '1',
    hasExplicitTaskState,
  }
}

const TASK_PAGE_STATE_STORAGE_KEY = 'time_assistant_task_page_state'

function readStoredTaskPageState() {
  try {
    const raw = localStorage.getItem(TASK_PAGE_STATE_STORAGE_KEY)
    if (!raw) {
      return null
    }
    const parsed = JSON.parse(raw)
    return {
      selectedGroupId: String(parsed?.selectedGroupId || ''),
      selectedListId: String(parsed?.selectedListId || ''),
      selectedTag: String(parsed?.selectedTag || ''),
      selectedTaskId: parsed?.selectedTaskId ?? null,
      showCompleted: Boolean(parsed?.showCompleted),
      taskView: ['list', 'quadrant', 'calendar'].includes(parsed?.taskView) ? parsed.taskView : 'list',
      calendarMode: ['log', 'month', 'week', 'three-day', 'day'].includes(parsed?.calendarMode) ? parsed.calendarMode : 'log',
    }
  } catch (_error) {
    return null
  }
}

const initialRouteState = readRouteStateFromLocation()
const storedTaskPageState = readStoredTaskPageState()
const initialTaskPageState = initialRouteState.page === 'tasks' && initialRouteState.hasExplicitTaskState
  ? {
      selectedGroupId: initialRouteState.selectedGroupId,
      selectedListId: initialRouteState.selectedListId,
      selectedTag: initialRouteState.selectedTag,
      selectedTaskId: initialRouteState.selectedTaskId,
      showCompleted: initialRouteState.showCompleted,
      taskView: initialRouteState.taskView,
      calendarMode: initialRouteState.calendarMode,
    }
  : (storedTaskPageState || {
      selectedGroupId: '',
      selectedListId: '',
      selectedTag: '',
      selectedTaskId: null,
      showCompleted: false,
      taskView: 'list',
      calendarMode: 'log',
    })

const taskForm = reactive({
  title: '',
  description: '',
  priority: 'medium',
  estimated_duration_minutes: '',
  weekly_goal_id: '',
  tags: [],
  start_at: '',
  due_date: '',
  reminder_at: '',
  auto_complete_on_overdue: false,
  notify_enabled: false,
  notify_offset_minutes: 30,
  notify_channels: [],
  recurrence_rule: '',
  recurrence_interval: 1,
  recurrence_end_at: '',
})

const quickCaptureForm = reactive({
  raw_text: '',
  title: '',
  description: '',
  priority: 'medium',
  estimated_duration_minutes: '',
  weekly_goal_id: '',
  tags_text: '',
  start_at: '',
  due_date: '',
  list_id: '',
  notify_enabled: false,
  notify_offset_minutes: 30,
  notify_channels: [],
  auto_complete_on_overdue: false,
  recurrence_rule: '',
  recurrence_interval: 1,
  recurrence_end_at: '',
})

const ui = reactive({
  loading: false,
  authMode: 'login',
  message: '',
  error: '',
  selectedGroupId: initialTaskPageState.selectedGroupId,
  selectedListId: initialTaskPageState.selectedListId,
  selectedTag: initialTaskPageState.selectedTag,
  selectedTaskId: initialTaskPageState.selectedTaskId,
  page: initialRouteState.page,
  planningProposalId: initialRouteState.proposalId,
  planningView: initialRouteState.planningView,
  weeklyReportId: initialRouteState.weeklyReportId,
  settingsSection: initialRouteState.settingsSection,
  showCompleted: Boolean(initialTaskPageState.showCompleted),
  showOnboarding: false,
})
const taskPageView = ref(initialTaskPageState.taskView || 'list')
const taskPageCalendarMode = ref(initialTaskPageState.calendarMode || 'log')
const quickCaptureOpen = ref(false)
const quickCaptureParsing = ref(false)
const quickCaptureSubmitting = ref(false)
const quickCaptureHint = ref('')
const quickCaptureOpenPanel = ref('')
const quickCaptureFab = reactive({
  x: null,
  y: null,
  pointerId: null,
  startX: 0,
  startY: 0,
  originX: 0,
  originY: 0,
  dragging: false,
  moved: false,
  suppressClickUntil: 0,
})

const listGroups = ref([])
const lists = ref([])
const tasks = ref([])
const allTasks = ref([])
const planningTasks = ref([])
const currentWeeklyGoals = ref([])
const tagCatalog = ref([])
const notifyConfigs = ref([])
const taskStats = reactive({
  pending_count: 0,
  active_count: 0,
  completed_count: 0,
  scheduled_pending_count: 0,
})
const taskFeedState = reactive({
  pageSize: 100,
  nextPage: 1,
  historyPage: 1,
  hasMore: false,
  loadingMore: false,
  initialLoading: false,
  usesRecentWindow: false,
  recentWindowDays: 3,
})
const isAuthenticated = computed(() => Boolean(auth.token))
const recurrenceOptions = [
  { value: '', label: '不重复' },
  { value: 'daily', label: '每天' },
  { value: 'weekdays', label: '工作日' },
  { value: 'weekly', label: '每周' },
  { value: 'monthly', label: '每月' },
]
const quickCaptureFabStyle = computed(() => {
  if (quickCaptureFab.x === null || quickCaptureFab.y === null) {
    return {}
  }
  return {
    left: `${quickCaptureFab.x}px`,
    top: `${quickCaptureFab.y}px`,
    right: 'auto',
    bottom: 'auto',
  }
})
const quickCaptureTargetListId = computed(() => {
  if (quickCaptureForm.list_id && lists.value.some((item) => String(item.id) === String(quickCaptureForm.list_id))) {
    return String(quickCaptureForm.list_id)
  }
  if (ui.selectedListId && lists.value.some((item) => String(item.id) === String(ui.selectedListId))) {
    return String(ui.selectedListId)
  }
  const inbox = lists.value.find((item) => String(item.name || '').trim().toLowerCase() === 'inbox')
  return String(inbox?.id || lists.value[0]?.id || '')
})

function mergeTaskIntoCollection(collection, taskId, updater) {
  return collection.map((item) => {
    if (String(item.id) !== String(taskId)) {
      return item
    }
    return updater(item)
  })
}

function removeTaskFromCollection(collection, taskId) {
  return collection.filter((item) => String(item.id) !== String(taskId))
}

function mergeTasksById(existing, incoming) {
  const byId = new Map()
  for (const item of existing || []) {
    byId.set(String(item.id), item)
  }
  for (const item of incoming || []) {
    byId.set(String(item.id), item)
  }
  return Array.from(byId.values())
}

function setMessage(message) {
  ui.message = message
  ui.error = ''
}

function setError(message) {
  ui.error = message
  ui.message = ''
}

function resetQuickCaptureForm() {
  quickCaptureForm.raw_text = ''
  quickCaptureForm.title = ''
  quickCaptureForm.description = ''
  quickCaptureForm.priority = 'medium'
  quickCaptureForm.estimated_duration_minutes = ''
  quickCaptureForm.weekly_goal_id = ''
  quickCaptureForm.tags_text = ''
  quickCaptureForm.start_at = ''
  quickCaptureForm.due_date = ''
  quickCaptureForm.list_id = quickCaptureTargetListId.value
  quickCaptureForm.notify_enabled = false
  quickCaptureForm.notify_offset_minutes = 30
  quickCaptureForm.notify_channels = []
  quickCaptureForm.auto_complete_on_overdue = false
  quickCaptureForm.recurrence_rule = ''
  quickCaptureForm.recurrence_interval = 1
  quickCaptureForm.recurrence_end_at = ''
  quickCaptureHint.value = ''
  quickCaptureOpenPanel.value = ''
}

function openQuickCaptureModal(seedText = '') {
  if (!lists.value.length) {
    setError('请先创建一个清单，再使用快速捕获')
    return
  }
  resetQuickCaptureForm()
  if (seedText) {
    quickCaptureForm.raw_text = seedText
  }
  quickCaptureOpen.value = true
}

function closeQuickCaptureModal() {
  quickCaptureOpen.value = false
  quickCaptureHint.value = ''
  quickCaptureOpenPanel.value = ''
}

function ensureQuickCaptureFabPosition() {
  if (quickCaptureFab.x !== null && quickCaptureFab.y !== null) {
    return
  }
  quickCaptureFab.x = 16
  quickCaptureFab.y = Math.max(16, window.innerHeight - 74)
}

function normalizeTagText(value) {
  return String(value || '')
    .split(/[,\s]+/)
    .map((item) => item.trim().replace(/^#/, ''))
    .filter(Boolean)
}

function toDateTimeLocalValue(value) {
  if (!value) {
    return ''
  }
  return String(value).replace('Z', '').slice(0, 16)
}

function formatQuickCaptureDateLabel(value) {
  const normalized = toDateTimeLocalValue(value)
  if (!normalized) {
    return ''
  }
  return normalized.replace('T', ' ')
}

function resetInlineTaskForm() {
  taskForm.title = ''
  taskForm.description = ''
  taskForm.priority = 'medium'
  taskForm.estimated_duration_minutes = ''
  taskForm.weekly_goal_id = ''
  taskForm.tags = []
  taskForm.start_at = ''
  taskForm.due_date = ''
  taskForm.reminder_at = ''
  taskForm.auto_complete_on_overdue = false
  taskForm.notify_enabled = false
  taskForm.notify_offset_minutes = 30
  taskForm.notify_channels = []
  taskForm.recurrence_rule = ''
  taskForm.recurrence_interval = 1
  taskForm.recurrence_end_at = ''
}

const quickCaptureMetaSummary = computed(() => {
  const summary = []
  if (quickCaptureForm.start_at || quickCaptureForm.due_date) {
    const startLabel = formatQuickCaptureDateLabel(quickCaptureForm.start_at)
    const dueLabel = formatQuickCaptureDateLabel(quickCaptureForm.due_date)
    if (startLabel && dueLabel) {
      summary.push(`时间 ${startLabel} → ${dueLabel}`)
    } else if (startLabel) {
      summary.push(`开始 ${startLabel}`)
    } else if (dueLabel) {
      summary.push(`截止 ${dueLabel}`)
    }
  }
  if (quickCaptureForm.estimated_duration_minutes) {
    summary.push(`时长 ${quickCaptureForm.estimated_duration_minutes} 分钟`)
  }
  if (quickCaptureForm.weekly_goal_id) {
    const goal = currentWeeklyGoals.value.find((item) => String(item.id) === String(quickCaptureForm.weekly_goal_id))
    if (goal?.title) {
      summary.push(`周目标 ${goal.title}`)
    }
  }
  if (quickCaptureForm.notify_enabled) {
    summary.push(`提醒 ${quickCaptureForm.notify_offset_minutes} 分钟前`)
  }
  if (quickCaptureForm.recurrence_rule) {
    const option = recurrenceOptions.find((item) => item.value === quickCaptureForm.recurrence_rule)
    summary.push(`重复 ${option?.label || quickCaptureForm.recurrence_rule}`)
  }
  if (quickCaptureForm.auto_complete_on_overdue) {
    summary.push('自动清理 已开启')
  }
  if (quickCaptureForm.tags_text) {
    summary.push(`标签 ${quickCaptureForm.tags_text}`)
  }
  return summary
})

function ensureQuickCaptureNotifyChannels() {
  if (!quickCaptureForm.notify_enabled) {
    quickCaptureForm.notify_channels = []
    return
  }
  const enabledChannels = getEnabledNotifyChannels()
  const current = Array.isArray(quickCaptureForm.notify_channels)
    ? quickCaptureForm.notify_channels.filter((item) => enabledChannels.includes(item))
    : []
  quickCaptureForm.notify_channels = current.length ? current : (enabledChannels[0] ? [enabledChannels[0]] : [])
}

function toggleQuickCaptureNotifyChannel(channel) {
  if (!getEnabledNotifyChannels().includes(channel)) {
    return
  }
  const current = new Set(Array.isArray(quickCaptureForm.notify_channels) ? quickCaptureForm.notify_channels : [])
  if (current.has(channel)) {
    current.delete(channel)
  } else {
    current.add(channel)
  }
  quickCaptureForm.notify_channels = Array.from(current)
}

function toggleQuickCapturePanel(panel) {
  quickCaptureOpenPanel.value = quickCaptureOpenPanel.value === panel ? '' : panel
}

function handleQuickCaptureFabPointerDown(event) {
  ensureQuickCaptureFabPosition()
  quickCaptureFab.pointerId = event.pointerId
  quickCaptureFab.startX = event.clientX
  quickCaptureFab.startY = event.clientY
  quickCaptureFab.originX = Number(quickCaptureFab.x || 0)
  quickCaptureFab.originY = Number(quickCaptureFab.y || 0)
  quickCaptureFab.dragging = true
  quickCaptureFab.moved = false
}

function handleQuickCaptureFabPointerMove(event) {
  if (!quickCaptureFab.dragging || event.pointerId !== quickCaptureFab.pointerId) {
    return
  }
  const nextX = quickCaptureFab.originX + (event.clientX - quickCaptureFab.startX)
  const nextY = quickCaptureFab.originY + (event.clientY - quickCaptureFab.startY)
  const maxX = Math.max(16, window.innerWidth - 100)
  const maxY = Math.max(16, window.innerHeight - 60)
  quickCaptureFab.x = Math.min(maxX, Math.max(16, nextX))
  quickCaptureFab.y = Math.min(maxY, Math.max(16, nextY))
  if (Math.abs(event.clientX - quickCaptureFab.startX) > 4 || Math.abs(event.clientY - quickCaptureFab.startY) > 4) {
    quickCaptureFab.moved = true
    quickCaptureFab.suppressClickUntil = Date.now() + 220
  }
}

function handleQuickCaptureFabPointerUp(event) {
  if (event.pointerId !== quickCaptureFab.pointerId) {
    return
  }
  quickCaptureFab.pointerId = null
  quickCaptureFab.dragging = false
}

function handleQuickCaptureFabClick() {
  if (Date.now() < quickCaptureFab.suppressClickUntil) {
    return
  }
  openQuickCaptureModal(taskForm.title)
}

function syncAuthUrl() {
  const url = new URL(normalizeLoggedOutUrl(window.location.href), window.location.origin)
  if (ui.authMode === 'reset' && resetForm.token) {
    url.searchParams.set('auth_mode', 'reset')
    url.searchParams.set('reset_token', resetForm.token)
  } else {
    url.searchParams.delete('auth_mode')
    url.searchParams.delete('reset_token')
  }
  window.history.replaceState({}, '', `${url.pathname}${url.search}${url.hash}`)
}

function syncPageUrl() {
  const url = new URL(window.location.href)
  if (!auth.token) {
    window.history.replaceState({}, '', normalizeLoggedOutUrl(url.href))
    return
  }

  url.searchParams.delete('view')
  url.searchParams.delete('proposal')
  url.searchParams.delete('report')
  url.searchParams.delete('section')
  url.searchParams.delete('task_view')
  url.searchParams.delete('calendar_mode')
  url.searchParams.delete('scope')
  url.searchParams.delete('list')
  url.searchParams.delete('group')
  url.searchParams.delete('tag')
  url.searchParams.delete('task')
  url.searchParams.delete('completed')

  if (ui.page === 'planning') {
    url.pathname = '/planning'
    if (ui.planningView === 'weekly') {
      url.searchParams.set('view', 'weekly')
      if (ui.weeklyReportId) {
        url.searchParams.set('report', ui.weeklyReportId)
      }
    } else if (ui.planningView === 'goals') {
      url.searchParams.set('view', 'goals')
    } else if (ui.planningProposalId) {
      url.searchParams.set('proposal', ui.planningProposalId)
    }
  } else if (ui.page === 'settings') {
    url.pathname = '/settings'
    if (ui.settingsSection && ui.settingsSection !== 'task-sources') {
      url.searchParams.set('section', ui.settingsSection)
    }
  } else if (ui.page === 'today') {
    url.pathname = '/today'
  } else {
    url.pathname = '/'
    url.searchParams.set('task_view', taskPageView.value)
    if (taskPageView.value === 'calendar') {
      url.searchParams.set('calendar_mode', taskPageCalendarMode.value)
    }
    if (ui.showCompleted) {
      url.searchParams.set('scope', 'completed')
      url.searchParams.set('completed', '1')
    } else if (ui.selectedTag) {
      url.searchParams.set('scope', 'tag')
      url.searchParams.set('tag', ui.selectedTag)
    } else if (ui.selectedGroupId) {
      url.searchParams.set('scope', 'group')
      url.searchParams.set('group', ui.selectedGroupId)
    } else if (ui.selectedListId) {
      url.searchParams.set('scope', 'list')
      url.searchParams.set('list', ui.selectedListId)
    } else {
      url.searchParams.set('scope', 'all')
    }
    if (ui.selectedTaskId !== null && ui.selectedTaskId !== undefined && ui.selectedTaskId !== '') {
      url.searchParams.set('task', String(ui.selectedTaskId))
    }
  }

  window.history.replaceState({}, '', `${url.pathname}${url.search}${url.hash}`)
}

function applyPageStateFromUrl() {
  const routeState = readRouteStateFromLocation()
  if (routeState.page === 'planning') {
    ui.page = 'planning'
    ui.planningProposalId = routeState.proposalId
    ui.planningView = routeState.planningView
    ui.weeklyReportId = routeState.weeklyReportId
    ui.settingsSection = 'task-sources'
    return
  }
  if (routeState.page === 'settings') {
    ui.page = 'settings'
    ui.planningProposalId = ''
    ui.planningView = 'plans'
    ui.weeklyReportId = ''
    ui.settingsSection = routeState.settingsSection
    return
  }
  if (routeState.page === 'today') {
    ui.page = 'today'
    ui.planningProposalId = ''
    ui.planningView = 'plans'
    ui.weeklyReportId = ''
    ui.settingsSection = 'task-sources'
    return
  }
  ui.page = 'tasks'
  ui.planningProposalId = ''
  ui.planningView = 'plans'
  ui.weeklyReportId = ''
  ui.settingsSection = 'task-sources'
  taskPageView.value = routeState.taskView || 'list'
  taskPageCalendarMode.value = routeState.calendarMode || 'log'
  ui.selectedGroupId = routeState.selectedGroupId || ''
  ui.selectedListId = routeState.selectedListId || ''
  ui.selectedTag = routeState.selectedTag || ''
  ui.selectedTaskId = routeState.selectedTaskId || null
  ui.showCompleted = Boolean(routeState.showCompleted)
}

function setAuthMode(mode) {
  ui.authMode = mode
  ui.message = ''
  ui.error = ''

  if (mode !== 'forgot') {
    forgotForm.email = ''
  }
  if (mode !== 'reset') {
    resetForm.token = ''
    resetForm.new_password = ''
    resetForm.confirm_password = ''
  }

  syncAuthUrl()
}

function saveAuth(token, user) {
  auth.token = token
  auth.user = user
  localStorage.setItem('time_assistant_token', token)
  localStorage.setItem('time_assistant_user', JSON.stringify(user))
}

function clearAuth() {
  auth.token = ''
  auth.user = null
  listGroups.value = []
  lists.value = []
  tasks.value = []
  allTasks.value = []
  planningTasks.value = []
  currentWeeklyGoals.value = []
  notifyConfigs.value = []
  tagCatalog.value = []
  ui.selectedGroupId = ''
  ui.selectedListId = ''
  ui.selectedTag = ''
  ui.selectedTaskId = null
  ui.showCompleted = false
  ui.page = 'tasks'
  ui.planningProposalId = ''
  ui.planningView = 'plans'
  ui.weeklyReportId = ''
  ui.settingsSection = 'task-sources'
  localStorage.removeItem('time_assistant_token')
  localStorage.removeItem('time_assistant_user')
  localStorage.removeItem(TASK_PAGE_STATE_STORAGE_KEY)
}

async function request(path, options = {}) {
  const headers = {
    'Content-Type': 'application/json',
    ...(options.headers || {}),
  }
  if (auth.token) {
    headers.Authorization = `Bearer ${auth.token}`
  }

  const response = await fetch(`${apiBase}${path}`, {
    ...options,
    headers,
  })
  const data = await response.json().catch(() => ({}))
  if (!response.ok) {
    const error = new Error(data.message || 'Request failed')
    error.status = response.status
    throw error
  }
  return data
}

async function loadLists(options = {}) {
  const { autoSelectDefault = false } = options
  const data = await request('/api/lists')
  lists.value = data
  if (ui.selectedListId && !data.some((item) => String(item.id) === String(ui.selectedListId))) {
    ui.selectedListId = ''
  }
  if (
    autoSelectDefault
    && taskPageView.value === 'list'
    && !ui.selectedGroupId
    && !ui.selectedListId
    && !ui.selectedTag
    && !ui.showCompleted
    && !readRouteStateFromLocation().hasExplicitTaskState
  ) {
    ui.selectedListId = pickDefaultListId(data)
  }
}

async function loadListGroups() {
  listGroups.value = await request('/api/list-groups')
  if (ui.selectedGroupId && !listGroups.value.some((item) => String(item.id) === String(ui.selectedGroupId))) {
    ui.selectedGroupId = ''
  }
}

function updateTaskStats(payload = null) {
  taskStats.pending_count = Number(payload?.pending_count || 0)
  taskStats.active_count = Number(payload?.active_count || taskStats.pending_count || 0)
  taskStats.completed_count = Number(payload?.completed_count || 0)
  taskStats.scheduled_pending_count = Number(payload?.scheduled_pending_count || 0)
}

async function loadTagCatalog() {
  tagCatalog.value = await request('/api/tags')
}

async function loadNotifyConfigs() {
  notifyConfigs.value = await request('/api/notify-configs')
}

function shouldUseRecentWindowForCurrentTaskScope() {
  return !ui.selectedListId && !ui.selectedGroupId && !ui.selectedTag
}

function buildTaskFeedQuery(page, append = false) {
  const params = new URLSearchParams()
  params.set('paginate', 'true')
  params.set('page', String(page))
  params.set('page_size', String(taskFeedState.pageSize))

  const selectedGroupListIds = ui.selectedGroupId
    ? lists.value
      .filter((item) => String(item.group_id) === String(ui.selectedGroupId))
      .map((item) => String(item.id))
      .filter(Boolean)
    : []

  if (ui.selectedListId) {
    params.set('list_id', ui.selectedListId)
    params.set('status', 'pending')
  } else if (selectedGroupListIds.length) {
    params.set('list_ids', selectedGroupListIds.join(','))
    params.set('status', 'pending')
  } else if (ui.selectedTag) {
    params.set('tag', ui.selectedTag)
    params.set('status', 'pending')
  } else if (ui.showCompleted) {
    params.set('status', 'completed')
  }

  const useRecentWindow = shouldUseRecentWindowForCurrentTaskScope()
  taskFeedState.usesRecentWindow = useRecentWindow
  if (useRecentWindow) {
    if (append) {
      params.set('exclude_recent_days', String(taskFeedState.recentWindowDays))
    } else {
      params.set('recent_days', String(taskFeedState.recentWindowDays))
    }
  }
  return params.toString()
}

async function loadAllTasks(options = {}) {
  const append = Boolean(options.append)
  if (ui.selectedGroupId) {
    const selectedGroupListIds = lists.value
      .filter((item) => String(item.group_id) === String(ui.selectedGroupId))
      .map((item) => String(item.id))
      .filter(Boolean)
    if (!selectedGroupListIds.length) {
      allTasks.value = []
      updateTaskStats()
      taskFeedState.hasMore = false
      taskFeedState.loadingMore = false
      taskFeedState.initialLoading = false
      return
    }
  }
  const useRecentWindow = shouldUseRecentWindowForCurrentTaskScope()
  const page = append
    ? (useRecentWindow ? taskFeedState.historyPage : taskFeedState.nextPage)
    : 1
  if (append) {
    if (taskFeedState.loadingMore || !taskFeedState.hasMore) {
      return
    }
    taskFeedState.loadingMore = true
  } else {
    taskFeedState.initialLoading = true
  }

  try {
    const data = await request(`/api/tasks?${buildTaskFeedQuery(page, append)}`)
    const items = Array.isArray(data?.items) ? data.items : []
    updateTaskStats(data?.stats)
    allTasks.value = append ? mergeTasksById(allTasks.value, items) : items
    if (!append) {
      taskFeedState.nextPage = 2
      taskFeedState.historyPage = 1
    } else if (useRecentWindow) {
      taskFeedState.historyPage = page + 1
    } else {
      taskFeedState.nextPage = page + 1
    }
    if (taskFeedState.usesRecentWindow && !append) {
      taskFeedState.hasMore = true
    } else {
      taskFeedState.hasMore = Boolean(data?.pagination?.has_more)
    }
  } finally {
    taskFeedState.loadingMore = false
    taskFeedState.initialLoading = false
  }
}

async function loadTasks() {
  const data = [...allTasks.value]
  tasks.value = data
  if (!data.find((item) => String(item.id) === String(ui.selectedTaskId))) {
    ui.selectedTaskId = null
  }
}

async function loadPlanningTasks() {
  planningTasks.value = await request('/api/tasks')
}

async function loadCurrentWeeklyGoals() {
  const data = await request('/api/weekly-goals/current')
  currentWeeklyGoals.value = Array.isArray(data?.items) ? data.items : []
}

async function handleOpenPlanning(proposalId = '') {
  ui.page = 'planning'
  ui.planningView = 'plans'
  ui.planningProposalId = proposalId || ''
  ui.weeklyReportId = ''
  try {
    await loadPlanningTasks()
  } catch (error) {
    setError(error.message)
  }
}

async function ensureStarterList() {
  const currentLists = await request('/api/lists')
  if (currentLists.length > 0) {
    return
  }
  await request('/api/lists', {
    method: 'POST',
    body: JSON.stringify({
      name: 'Inbox',
      description: '前端首次登录自动创建',
    }),
  })
}

async function hydrateApp() {
  await Promise.all([
    loadListGroups(),
    loadLists({ autoSelectDefault: true }),
    loadNotifyConfigs(),
    loadTagCatalog(),
    loadCurrentWeeklyGoals(),
  ])
  await loadAllTasks()
  await loadTasks()
}

async function handleSettingsBack() {
  ui.page = 'tasks'
  try {
    await hydrateApp()
  } catch (error) {
    setError(error.message)
  }
}

async function handleSettingsChanged() {
  try {
    await hydrateApp()
  } catch (error) {
    setError(error.message)
  }
}

async function handlePlanningBack() {
  ui.page = 'tasks'
  ui.planningProposalId = ''
  ui.planningView = 'plans'
  ui.weeklyReportId = ''
  planningTasks.value = []
  try {
    await hydrateApp()
  } catch (error) {
    setError(error.message)
  }
}

async function handleTodayDataChanged() {
  try {
    await hydrateApp()
  } catch (error) {
    setError(error.message)
  }
}

function getEnabledNotifyChannels() {
  return notifyConfigs.value
    .filter((item) => item?.enabled)
    .map((item) => item.provider)
    .filter(Boolean)
}

function prepareTaskPayload(payload, currentTask = null) {
  const nextPayload = { ...payload }
  if (Object.prototype.hasOwnProperty.call(nextPayload, 'estimated_duration_minutes')) {
    if (nextPayload.estimated_duration_minutes === '' || nextPayload.estimated_duration_minutes === undefined) {
      nextPayload.estimated_duration_minutes = null
    } else if (nextPayload.estimated_duration_minutes !== null) {
      nextPayload.estimated_duration_minutes = Number(nextPayload.estimated_duration_minutes)
    }
  }
  const finalNotifyEnabled = typeof nextPayload.notify_enabled === 'boolean'
    ? nextPayload.notify_enabled
    : Boolean(currentTask?.notify_enabled)

  if (!finalNotifyEnabled) {
    if ('notify_enabled' in nextPayload) {
      nextPayload.notify_channels = []
    }
    return nextPayload
  }

  const currentChannels = Array.isArray(currentTask?.notify_channels)
    ? currentTask.notify_channels
    : []
  const hasExplicitChannels = Object.prototype.hasOwnProperty.call(nextPayload, 'notify_channels')
  const requestedChannels = hasExplicitChannels
    ? (Array.isArray(nextPayload.notify_channels) ? nextPayload.notify_channels : [])
    : currentChannels
  const resolvedChannels = requestedChannels.length
    ? requestedChannels
    : (hasExplicitChannels ? [] : getEnabledNotifyChannels())

  if (!resolvedChannels.length) {
    throw new Error('已开启提醒，但还没有选择通知方式。请先在设置页启用通知组件，并至少选择一个通道。')
  }

  nextPayload.notify_channels = resolvedChannels
  return nextPayload
}

async function handleLogin() {
  ui.loading = true
  try {
    const data = await request('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify(loginForm),
    })
    saveAuth(data.token, data.user)
    applyPageStateFromUrl()
    await hydrateApp()
    const prefs = await request('/api/user-preferences')
    ui.showOnboarding = !prefs.onboarding_completed
    setMessage(`已登录：${data.user.username}`)
  } catch (error) {
    setError(error.message)
  } finally {
    ui.loading = false
  }
}

async function handleRegister() {
  ui.loading = true
  try {
    const data = await request('/api/auth/register', {
      method: 'POST',
      body: JSON.stringify(registerForm),
    })
    saveAuth(data.token, data.user)
    await ensureStarterList()
    await hydrateApp()
    const prefs = await request('/api/user-preferences')
    ui.showOnboarding = !prefs.onboarding_completed
    ui.page = 'tasks'
    setMessage(`注册成功：${data.user.username}`)
  } catch (error) {
    setError(error.message)
  } finally {
    ui.loading = false
  }
}

async function handleForgotPassword() {
  if (!forgotForm.email) {
    setError('请输入注册邮箱')
    return
  }
  ui.loading = true
  try {
    const data = await request('/api/auth/forgot-password', {
      method: 'POST',
      body: JSON.stringify(forgotForm),
    })
    forgotForm.email = ''
    setMessage(data.message || '如果该邮箱已注册，系统会向其发送密码重置邮件')
  } catch (error) {
    setError(error.message)
  } finally {
    ui.loading = false
  }
}

async function handleResetPassword() {
  if (!resetForm.token) {
    setError('缺少重置令牌，请重新打开邮件中的链接')
    return
  }
  if (!resetForm.new_password || !resetForm.confirm_password) {
    setError('请输入并确认新密码')
    return
  }
  if (resetForm.new_password !== resetForm.confirm_password) {
    setError('两次输入的新密码不一致')
    return
  }
  ui.loading = true
  try {
    await request('/api/auth/reset-password', {
      method: 'POST',
      body: JSON.stringify({
        token: resetForm.token,
        new_password: resetForm.new_password,
      }),
    })
    setAuthMode('login')
    setMessage('密码已重置，请使用新密码登录')
  } catch (error) {
    setError(error.message)
  } finally {
    ui.loading = false
  }
}

async function createTask() {
  if (!taskForm.title) {
    setError('任务标题不能为空')
    return
  }
  ui.loading = true
  try {
    const payload = prepareTaskPayload({
      title: taskForm.title,
      description: taskForm.description,
      priority: taskForm.priority,
      estimated_duration_minutes: taskForm.estimated_duration_minutes || null,
      weekly_goal_id: taskForm.weekly_goal_id ? Number(taskForm.weekly_goal_id) : null,
      tags: taskForm.tags,
      start_at: taskForm.start_at || null,
      due_date: taskForm.due_date || null,
      reminder_at: taskForm.reminder_at || null,
      auto_complete_on_overdue: taskForm.auto_complete_on_overdue,
      notify_enabled: taskForm.notify_enabled,
      notify_offset_minutes: Number(taskForm.notify_offset_minutes || 30),
      notify_channels: taskForm.notify_channels,
      list_id: Number(ui.selectedListId),
    })
    if (taskForm.recurrence_rule) {
      payload.recurrence_rule = taskForm.recurrence_rule
      payload.recurrence_interval = Number(taskForm.recurrence_interval || 1)
      if (taskForm.recurrence_end_at) {
        payload.recurrence_end_at = taskForm.recurrence_end_at
      }
    }
    try {
      await request('/api/tasks/natural-language', {
        method: 'POST',
        body: JSON.stringify({
          text: taskForm.title,
          list_id: Number(ui.selectedListId),
          description: payload.description,
          priority: payload.priority,
          estimated_duration_minutes: payload.estimated_duration_minutes,
          weekly_goal_id: payload.weekly_goal_id,
          start_at: payload.start_at,
          due_date: payload.due_date,
          tags: payload.tags,
          reminder_at: payload.reminder_at,
          auto_complete_on_overdue: payload.auto_complete_on_overdue,
          notify_enabled: payload.notify_enabled,
          notify_offset_minutes: payload.notify_offset_minutes,
          notify_channels: payload.notify_channels,
          recurrence_rule: payload.recurrence_rule,
          recurrence_interval: payload.recurrence_interval,
          recurrence_end_at: payload.recurrence_end_at,
        }),
      })
      setMessage('任务已通过自然语言创建')
    } catch (error) {
      if (!String(error.message).includes('Unable to parse time from text')) {
        throw error
      }
      await request('/api/tasks', {
        method: 'POST',
        body: JSON.stringify(payload),
      })
      setMessage('任务已创建')
    }
    resetInlineTaskForm()
    await loadLists()
    await loadTagCatalog()
    await loadAllTasks()
    await loadTasks()
  } catch (error) {
    setError(error.message)
  } finally {
    ui.loading = false
  }
}

function applyQuickCaptureParsedPayload(taskPayload, parsed) {
  quickCaptureForm.title = taskPayload.title || quickCaptureForm.title
  quickCaptureForm.description = taskPayload.description || quickCaptureForm.description
  quickCaptureForm.priority = taskPayload.priority || quickCaptureForm.priority
  quickCaptureForm.estimated_duration_minutes = taskPayload.estimated_duration_minutes || ''
  quickCaptureForm.start_at = toDateTimeLocalValue(taskPayload.start_at)
  quickCaptureForm.due_date = toDateTimeLocalValue(taskPayload.due_date)
  quickCaptureForm.list_id = String(taskPayload.list_id || quickCaptureTargetListId.value || '')
  const tags = Array.isArray(taskPayload.tags) ? taskPayload.tags : []
  quickCaptureForm.tags_text = tags.join(' ')
  if (taskPayload.start_at || taskPayload.due_date) {
    quickCaptureOpenPanel.value = 'schedule'
  } else if (taskPayload.estimated_duration_minutes) {
    quickCaptureOpenPanel.value = 'duration'
  } else if (tags.length) {
    quickCaptureOpenPanel.value = 'tags'
  }
  const parsedTitle = parsed?.title || taskPayload.title || '任务'
  quickCaptureHint.value = `已从文本中提取：${parsedTitle}`
}

async function parseQuickCaptureText() {
  if (!quickCaptureForm.raw_text.trim()) {
    setError('请先输入或粘贴一段任务文本')
    return
  }
  quickCaptureParsing.value = true
  try {
    const data = await request('/api/tasks/natural-language/parse', {
      method: 'POST',
      body: JSON.stringify({
        text: quickCaptureForm.raw_text,
        list_id: quickCaptureTargetListId.value ? Number(quickCaptureTargetListId.value) : null,
      }),
    })
    applyQuickCaptureParsedPayload(data.task_payload || {}, data.parsed || {})
    setMessage('已解析任务文本，可继续微调后保存')
  } catch (error) {
    setError(error.message)
  } finally {
    quickCaptureParsing.value = false
  }
}

function buildQuickCaptureCreatePayload() {
  const title = String(quickCaptureForm.title || '').trim()
  const targetListId = quickCaptureTargetListId.value
  return {
    title,
    description: quickCaptureForm.description || null,
    priority: quickCaptureForm.priority || 'medium',
    estimated_duration_minutes: quickCaptureForm.estimated_duration_minutes || null,
    weekly_goal_id: quickCaptureForm.weekly_goal_id ? Number(quickCaptureForm.weekly_goal_id) : null,
    start_at: quickCaptureForm.start_at || null,
    due_date: quickCaptureForm.due_date || null,
    list_id: Number(targetListId),
    tags: normalizeTagText(quickCaptureForm.tags_text),
    notify_enabled: Boolean(quickCaptureForm.notify_enabled),
    notify_offset_minutes: Number(quickCaptureForm.notify_offset_minutes || 30),
    notify_channels: Array.isArray(quickCaptureForm.notify_channels) ? quickCaptureForm.notify_channels : [],
    auto_complete_on_overdue: Boolean(quickCaptureForm.auto_complete_on_overdue),
    recurrence_rule: quickCaptureForm.recurrence_rule || null,
    recurrence_interval: Number(quickCaptureForm.recurrence_interval || 1),
    recurrence_end_at: quickCaptureForm.recurrence_end_at || null,
  }
}

async function submitQuickCapture() {
  if (!quickCaptureForm.title.trim()) {
    if (!quickCaptureForm.raw_text.trim()) {
      setError('请至少输入标题或粘贴一段任务文本')
      return
    }
    await parseQuickCaptureText()
    if (!quickCaptureForm.title.trim()) {
      return
    }
  }
  if (!quickCaptureTargetListId.value) {
    setError('请先选择一个清单')
    return
  }
  quickCaptureSubmitting.value = true
  try {
    const requestPayload = prepareTaskPayload(buildQuickCaptureCreatePayload())
    await request('/api/tasks', {
      method: 'POST',
      body: JSON.stringify(requestPayload),
    })
    closeQuickCaptureModal()
    resetQuickCaptureForm()
    setMessage('任务已快速创建')
    await loadLists()
    await loadTagCatalog()
    await loadAllTasks()
    await loadTasks()
  } catch (error) {
    setError(error.message)
  } finally {
    quickCaptureSubmitting.value = false
  }
}

async function createAdvancedTask(payload) {
  if (!ui.selectedListId) {
    setError('请先创建或选择清单')
    return
  }
  ui.loading = true
  try {
    const requestPayload = prepareTaskPayload({
      ...payload,
      list_id: Number(ui.selectedListId),
    })
    await request('/api/tasks', {
      method: 'POST',
      body: JSON.stringify(requestPayload),
    })
    await loadLists()
    await loadTagCatalog()
    await loadAllTasks()
    await loadTasks()
    setMessage('完整任务已创建')
  } catch (error) {
    setError(error.message)
  } finally {
    ui.loading = false
  }
}

async function createList(options = {}) {
  const payload = typeof options === 'object' && options !== null
    ? options
    : { groupId: options }
  const name = String(payload.name || '').trim()
  if (!name) {
    return
  }
  ui.loading = true
  try {
    const data = await request('/api/lists', {
      method: 'POST',
      body: JSON.stringify({
        name,
        description: payload.description || '由前端页面快速创建',
        group_id: payload.groupId !== null && payload.groupId !== undefined
          ? Number(payload.groupId)
          : (ui.selectedGroupId ? Number(ui.selectedGroupId) : null),
      }),
    })
    ui.selectedListId = String(data.id)
    ui.selectedTag = ''
    await loadLists()
    await loadAllTasks()
    await loadTasks()
    setMessage('清单已创建')
  } catch (error) {
    setError(error.message)
  } finally {
    ui.loading = false
  }
}

async function createListGroup(name) {
  if (!name || !String(name).trim()) {
    return
  }
  ui.loading = true
  try {
    const data = await request('/api/list-groups', {
      method: 'POST',
      body: JSON.stringify({
        name: String(name).trim(),
      }),
    })
    ui.selectedGroupId = String(data.id)
    ui.selectedListId = ''
    ui.selectedTag = ''
    await loadListGroups()
    await loadLists()
    await loadTasks()
    setMessage('清单分组已创建')
  } catch (error) {
    setError(error.message)
  } finally {
    ui.loading = false
  }
}

async function updateListGroup(groupId, payload) {
  ui.loading = true
  try {
    await request(`/api/list-groups/${groupId}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    })
    await loadListGroups()
    await loadLists()
    await loadAllTasks()
    await loadTasks()
    setMessage('清单分组已更新')
  } catch (error) {
    setError(error.message)
  } finally {
    ui.loading = false
  }
}

async function deleteListGroup(groupId) {
  ui.loading = true
  try {
    await request(`/api/list-groups/${groupId}`, {
      method: 'DELETE',
      body: JSON.stringify({}),
    })
    if (String(ui.selectedGroupId) === String(groupId)) {
      ui.selectedGroupId = ''
    }
    await loadListGroups()
    await loadLists()
    await loadAllTasks()
    await loadTasks()
    setMessage('清单分组已删除')
  } catch (error) {
    setError(error.message)
  } finally {
    ui.loading = false
  }
}

async function updateList(listId, payload) {
  ui.loading = true
  try {
    await request(`/api/lists/${listId}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    })
    await loadLists()
    await loadTagCatalog()
    await loadAllTasks()
    setMessage('清单已更新')
  } catch (error) {
    setError(error.message)
  } finally {
    ui.loading = false
  }
}

async function deleteList(listId) {
  ui.loading = true
  try {
    await request(`/api/lists/${listId}`, {
      method: 'DELETE',
      body: JSON.stringify({}),
    })
    if (String(ui.selectedListId) === String(listId)) {
      ui.selectedListId = ''
      ui.selectedTag = ''
      ui.selectedTaskId = null
    }
    await loadLists()
    await loadTagCatalog()
    await loadAllTasks()
    await loadTasks()
    setMessage('清单已删除')
  } catch (error) {
    setError(error.message)
  } finally {
    ui.loading = false
  }
}

async function toggleTask(task, options = {}) {
  ui.loading = true
  try {
    const requestPayload = task.status === 'completed' && options?.dueDate
      ? { due_date: options.dueDate }
      : {}
    tasks.value = mergeTaskIntoCollection(tasks.value, task.id, (item) => ({
      ...item,
      status: task.status === 'completed' ? 'pending' : 'completed',
      due_date: task.status === 'completed' && options?.dueDate ? options.dueDate : item.due_date,
    }))
    allTasks.value = mergeTaskIntoCollection(allTasks.value, task.id, (item) => ({
      ...item,
      status: task.status === 'completed' ? 'pending' : 'completed',
      due_date: task.status === 'completed' && options?.dueDate ? options.dueDate : item.due_date,
    }))
    const endpoint = task.status === 'completed'
      ? `/api/tasks/${task.id}/reopen`
      : `/api/tasks/${task.id}/complete`
    await request(endpoint, {
      method: 'POST',
      body: JSON.stringify(requestPayload),
    })
    await loadLists()
    await loadTagCatalog()
    await loadAllTasks()
    await loadTasks()
    setMessage(task.status === 'completed' ? '任务已重开' : '任务已完成')
  } catch (error) {
    setError(error.message)
  } finally {
    ui.loading = false
  }
}

async function updateTask(taskId, payload) {
  ui.loading = true
  try {
    const currentTask = allTasks.value.find((item) => String(item.id) === String(taskId))
    const requestPayload = prepareTaskPayload(payload, currentTask)
    tasks.value = mergeTaskIntoCollection(tasks.value, taskId, (item) => ({
      ...item,
      ...requestPayload,
    }))
    allTasks.value = mergeTaskIntoCollection(allTasks.value, taskId, (item) => ({
      ...item,
      ...requestPayload,
    }))
    await request(`/api/tasks/${taskId}`, {
      method: 'PATCH',
      body: JSON.stringify(requestPayload),
    })
    await loadLists()
    await loadTagCatalog()
    await loadAllTasks()
    await loadTasks()
    setMessage('任务已更新')
  } catch (error) {
    setError(error.message)
  } finally {
    ui.loading = false
  }
}

async function postponeTask(taskId, dueDate) {
  ui.loading = true
  try {
    await request(`/api/tasks/${taskId}/postpone`, {
      method: 'POST',
      body: JSON.stringify({ due_date: dueDate }),
    })
    await loadLists()
    await loadTagCatalog()
    await loadAllTasks()
    await loadTasks()
    setMessage('任务已延期')
  } catch (error) {
    setError(error.message)
  } finally {
    ui.loading = false
  }
}

async function moveTask(taskId, listId) {
  ui.loading = true
  try {
    const currentTask = allTasks.value.find((item) => String(item.id) === String(taskId))
    const targetListTaskCount = allTasks.value.filter((item) => {
      if (String(item.id) === String(taskId)) {
        return false
      }
      return String(item.list_id) === String(listId)
    }).length

    await request(`/api/tasks/${taskId}/move`, {
      method: 'POST',
      body: JSON.stringify({
        list_id: Number(listId),
        sort_order: targetListTaskCount,
      }),
    })
    await loadLists()
    await loadTagCatalog()
    await loadAllTasks()
    await loadTasks()
    const nextList = lists.value.find((item) => String(item.id) === String(listId))
    setMessage(`任务已移动到${nextList?.name ? `「${nextList.name}」` : '新清单'}`)
    if (currentTask && String(ui.selectedListId) === String(currentTask.list_id)) {
      ui.selectedTaskId = null
    }
  } catch (error) {
    setError(error.message)
  } finally {
    ui.loading = false
  }
}

async function deleteTask(taskId) {
  ui.loading = true
  try {
    tasks.value = removeTaskFromCollection(tasks.value, taskId)
    allTasks.value = removeTaskFromCollection(allTasks.value, taskId)
    await request(`/api/tasks/${taskId}`, {
      method: 'DELETE',
      body: JSON.stringify({}),
    })
    if (String(ui.selectedTaskId) === String(taskId)) {
      ui.selectedTaskId = null
    }
    await loadLists()
    await loadTagCatalog()
    await loadAllTasks()
    await loadTasks()
    setMessage('任务已删除')
  } catch (error) {
    setError(error.message)
  } finally {
    ui.loading = false
  }
}

async function togglePinTask(task) {
  ui.loading = true
  try {
    tasks.value = mergeTaskIntoCollection(tasks.value, task.id, (item) => ({
      ...item,
      is_pinned: !task.is_pinned,
    }))
    allTasks.value = mergeTaskIntoCollection(allTasks.value, task.id, (item) => ({
      ...item,
      is_pinned: !task.is_pinned,
    }))
    await request(`/api/tasks/${task.id}`, {
      method: 'PATCH',
      body: JSON.stringify({
        is_pinned: !task.is_pinned,
      }),
    })
    await loadLists()
    await loadTagCatalog()
    await loadAllTasks()
    await loadTasks()
    setMessage(task.is_pinned ? '已取消置顶' : '任务已置顶')
  } catch (error) {
    setError(error.message)
  } finally {
    ui.loading = false
  }
}

async function loadMoreTasks() {
  await loadAllTasks({ append: true })
  await loadTasks()
}

function selectList(listId) {
  ui.selectedGroupId = ''
  ui.selectedListId = listId
  ui.selectedTag = ''
  ui.showCompleted = false
  loadAllTasks().then(loadTasks).catch((error) => setError(error.message))
}

function selectListGroup(groupId) {
  ui.selectedGroupId = groupId
  ui.selectedListId = ''
  ui.selectedTag = ''
  ui.showCompleted = false
  loadAllTasks().then(loadTasks).catch((error) => setError(error.message))
}

function selectTag(tag) {
  ui.selectedTag = tag
  ui.selectedGroupId = ''
  ui.selectedListId = ''
  ui.showCompleted = false
  loadAllTasks().then(loadTasks).catch((error) => setError(error.message))
}

function selectCompleted() {
  ui.selectedTag = ''
  ui.selectedGroupId = ''
  ui.selectedListId = ''
  ui.showCompleted = true
  loadAllTasks().then(loadTasks).catch((error) => setError(error.message))
}

function selectTask(taskId) {
  ui.selectedTaskId = ui.selectedTaskId === taskId ? null : taskId
}

function logout() {
  clearAuth()
  setMessage('已退出登录')
}

function handleOnboardingComplete() {
  ui.showOnboarding = false
}

function handleOnboardingSkip() {
  ui.showOnboarding = false
}

function openTaskFromToday(task) {
  if (!task) {
    return
  }
  ui.page = 'tasks'
  taskPageView.value = 'list'
  ui.selectedGroupId = ''
  ui.selectedTag = ''
  ui.showCompleted = false
  ui.selectedListId = task.list_id ? String(task.list_id) : ''
  ui.selectedTaskId = task.id ?? null
}

function handlePopState() {
  if (!auth.token) {
    return
  }
  applyPageStateFromUrl()
}

function handleTaskPageViewChange(value) {
  taskPageView.value = ['list', 'quadrant', 'calendar'].includes(value) ? value : 'list'
}

function handleTaskPageCalendarModeChange(value) {
  taskPageCalendarMode.value = ['log', 'month', 'week', 'three-day', 'day'].includes(value) ? value : 'log'
}

function persistTaskPageState() {
  localStorage.setItem(TASK_PAGE_STATE_STORAGE_KEY, JSON.stringify({
    selectedGroupId: ui.selectedGroupId,
    selectedListId: ui.selectedListId,
    selectedTag: ui.selectedTag,
    selectedTaskId: ui.selectedTaskId,
    showCompleted: ui.showCompleted,
    taskView: taskPageView.value,
    calendarMode: taskPageCalendarMode.value,
  }))
}

function isTypingTarget(target) {
  const tagName = String(target?.tagName || '').toLowerCase()
  return target?.isContentEditable || ['input', 'textarea', 'select'].includes(tagName)
}

function handleGlobalKeydown(event) {
  if (!auth.token) {
    return
  }
  if ((event.metaKey || event.ctrlKey) && String(event.key || '').toLowerCase() === 'k') {
    if (!quickCaptureOpen.value && isTypingTarget(event.target)) {
      return
    }
    event.preventDefault()
    if (quickCaptureOpen.value) {
      closeQuickCaptureModal()
    } else {
      openQuickCaptureModal()
    }
    return
  }
  if (event.key === 'Escape' && quickCaptureOpen.value) {
    closeQuickCaptureModal()
  }
}

onMounted(async () => {
  const searchParams = new URLSearchParams(window.location.search)
  const authMode = searchParams.get('auth_mode')
  const resetToken = searchParams.get('reset_token')
  if (!auth.token && authMode === 'reset' && resetToken) {
    resetForm.token = resetToken
    ui.authMode = 'reset'
    syncAuthUrl()
  }

  if (auth.token) {
    try {
      applyPageStateFromUrl()
      await hydrateApp()
      if (ui.page === 'planning') {
        await loadPlanningTasks()
      }
      ensureQuickCaptureFabPosition()
      const prefs = await request('/api/user-preferences')
      ui.showOnboarding = !prefs.onboarding_completed
    } catch (error) {
      if (error?.status === 401) {
        clearAuth()
        setError('登录态失效，请重新登录')
      } else {
        setError(error?.message || '页面加载失败，请刷新重试')
      }
    }
  }

  window.addEventListener('popstate', handlePopState)
  window.addEventListener('keydown', handleGlobalKeydown)
  window.addEventListener('pointermove', handleQuickCaptureFabPointerMove)
  window.addEventListener('pointerup', handleQuickCaptureFabPointerUp)
})

onBeforeUnmount(() => {
  window.removeEventListener('popstate', handlePopState)
  window.removeEventListener('keydown', handleGlobalKeydown)
  window.removeEventListener('pointermove', handleQuickCaptureFabPointerMove)
  window.removeEventListener('pointerup', handleQuickCaptureFabPointerUp)
})

watch(
  [
    () => auth.token,
    () => ui.page,
    () => ui.planningProposalId,
    () => ui.planningView,
    () => ui.weeklyReportId,
    () => ui.settingsSection,
    () => ui.selectedGroupId,
    () => ui.selectedListId,
    () => ui.selectedTag,
    () => ui.selectedTaskId,
    () => ui.showCompleted,
    () => taskPageView.value,
    () => taskPageCalendarMode.value,
  ],
  () => {
    syncPageUrl()
  },
)

watch(
  [
    () => ui.selectedGroupId,
    () => ui.selectedListId,
    () => ui.selectedTag,
    () => ui.selectedTaskId,
    () => ui.showCompleted,
    () => taskPageView.value,
    () => taskPageCalendarMode.value,
  ],
  () => {
    persistTaskPageState()
  },
  { immediate: true },
)
</script>

<template>
  <OnboardingWizard
    v-if="isAuthenticated && ui.showOnboarding"
    :token="auth.token"
    @complete="handleOnboardingComplete"
    @skip="handleOnboardingSkip"
  />

  <AuthPage
    v-else-if="!isAuthenticated"
    :auth-mode="ui.authMode"
    :login-form="loginForm"
    :forgot-form="forgotForm"
    :reset-form="resetForm"
    :register-form="registerForm"
    :loading="ui.loading"
    :message="ui.message"
    :error="ui.error"
    @switch-mode="setAuthMode"
    @login="handleLogin"
    @forgot-password="handleForgotPassword"
    @reset-password="handleResetPassword"
    @register="handleRegister"
  />

  <SettingsPage
    v-else-if="ui.page === 'settings'"
    :user="auth.user"
    :token="auth.token"
    :lists="lists"
    :initial-section="ui.settingsSection"
    @back="handleSettingsBack"
    @open-today="ui.page = 'today'"
    @open-planning="handleOpenPlanning"
    @section-change="(section) => { ui.settingsSection = section || 'task-sources' }"
    @configs-updated="handleSettingsChanged"
    @logout="logout"
  />

  <PlanningPage
    v-else-if="ui.page === 'planning'"
    :user="auth.user"
    :token="auth.token"
    :lists="lists"
    :all-tasks="planningTasks"
    :current-weekly-goals="currentWeeklyGoals"
    :initial-proposal-id="ui.planningProposalId"
    :initial-view="ui.planningView"
    :initial-weekly-report-id="ui.weeklyReportId"
    @back="handlePlanningBack"
    @open-today="ui.page = 'today'"
    @open-settings="ui.page = 'settings'"
    @view-change="(view) => { ui.planningView = view || 'plans' }"
    @proposal-change="(proposalId) => { ui.planningProposalId = proposalId || '' }"
    @weekly-report-change="(reportId) => { ui.weeklyReportId = reportId || '' }"
    @weekly-goals-change="loadCurrentWeeklyGoals"
    @logout="logout"
  />

  <TodayPage
    v-else-if="ui.page === 'today'"
    :user="auth.user"
    :token="auth.token"
    :lists="lists"
    :weekly-goals="currentWeeklyGoals"
    :all-tasks="allTasks"
    @navigate-home="ui.page = 'tasks'"
    @open-planning="(proposalId) => { ui.page = 'planning'; ui.planningView = 'plans'; ui.planningProposalId = proposalId || ''; ui.weeklyReportId = '' }"
    @open-settings="ui.page = 'settings'"
    @open-task="openTaskFromToday"
    @tasks-changed="handleTodayDataChanged"
    @logout="logout"
  />

  <TasksPage
    v-else
    :user="auth.user"
    :token="auth.token"
    :list-groups="listGroups"
    :lists="lists"
    :tasks="tasks"
    :all-tasks="allTasks"
    :notify-configs="notifyConfigs"
    :tags="tagCatalog"
    :weekly-goals="currentWeeklyGoals"
    :selected-group-id="ui.selectedGroupId"
    :selected-list-id="ui.selectedListId"
    :selected-task-id="ui.selectedTaskId"
    :selected-tag="ui.selectedTag"
    :show-completed="ui.showCompleted"
    :task-stats="taskStats"
    :has-more-tasks="taskFeedState.hasMore"
    :loading-more-tasks="taskFeedState.loadingMore"
    :initial-view="taskPageView"
    :initial-calendar-mode="taskPageCalendarMode"
    :task-form="taskForm"
    :loading="ui.loading"
    :message="ui.message"
    :error="ui.error"
    @select-list-group="selectListGroup"
    @select-list="selectList"
    @select-tag="selectTag"
    @select-completed="selectCompleted"
    @select-task="selectTask"
    @create-list-group="createListGroup"
    @update-list-group="updateListGroup"
    @delete-list-group="deleteListGroup"
    @create-list="createList"
    @update-list="updateList"
    @delete-list="deleteList"
    @create-task="createTask"
    @create-advanced-task="createAdvancedTask"
    @toggle-task="toggleTask"
    @toggle-pin-task="togglePinTask"
    @delete-task="deleteTask"
    @update-task="updateTask"
    @postpone-task="postponeTask"
    @move-task="moveTask"
    @load-more-tasks="loadMoreTasks"
    @close-task-detail="ui.selectedTaskId = null"
    @view-change="handleTaskPageViewChange"
    @calendar-mode-change="handleTaskPageCalendarModeChange"
    @open-today="ui.page = 'today'"
    @open-planning="handleOpenPlanning"
    @open-settings="ui.page = 'settings'"
    @logout="logout"
  />

  <button
    v-if="isAuthenticated"
    type="button"
    class="global-capture-fab"
    :style="quickCaptureFabStyle"
    aria-label="快速捕获任务"
    @pointerdown="handleQuickCaptureFabPointerDown"
    @click="handleQuickCaptureFabClick"
  >
    <AppIcon name="plus" :size="15" />
    <span>捕获</span>
  </button>

  <div v-if="isAuthenticated && quickCaptureOpen" class="modal-mask" @click.self="closeQuickCaptureModal">
    <div class="modal-panel quick-capture-modal">
      <div class="modal-head">
        <div>
          <p class="settings-panel-label">全局入口</p>
          <h2>快速捕获任务</h2>
        </div>
        <button type="button" class="ghost-button compact" @click="closeQuickCaptureModal">关闭</button>
      </div>
      <div class="modal-grid single-column-grid quick-capture-grid">
        <section class="quick-capture-panel quick-capture-parse-panel">
          <label class="field-block full">
            <span>粘贴文本</span>
            <textarea
              v-model="quickCaptureForm.raw_text"
              rows="3"
              placeholder="例如：明天下午 3 点和产品过需求，45 分钟，放到工作清单 #meeting"
            ></textarea>
          </label>
          <div class="quick-capture-actions-inline">
            <button type="button" class="ghost-button compact" :disabled="quickCaptureParsing || !quickCaptureForm.raw_text.trim()" @click="parseQuickCaptureText">
              {{ quickCaptureParsing ? '解析中...' : '从文本提取要素' }}
            </button>
            <span class="settings-inline-note">{{ quickCaptureHint || '可先粘贴一段文本，再自动抽取标题、时间和时长。' }}</span>
          </div>
        </section>

        <section class="quick-capture-panel quick-capture-form-panel">
          <div class="quick-capture-core-grid">
            <label class="field-block full">
              <span>标题</span>
              <input v-model="quickCaptureForm.title" type="text" placeholder="任务标题" />
            </label>
            <label class="field-block">
              <span>清单</span>
              <select v-model="quickCaptureForm.list_id">
                <option disabled value="">请选择清单</option>
                <option v-for="list in lists" :key="`quick-capture-list-${list.id}`" :value="String(list.id)">
                  {{ list.name }}
                </option>
              </select>
            </label>
            <label class="field-block">
              <span>优先级</span>
              <select v-model="quickCaptureForm.priority">
                <option value="high">high</option>
                <option value="medium">medium</option>
                <option value="low">low</option>
              </select>
            </label>
            <label class="field-block full">
              <span>更多设置</span>
              <div class="composer-tools quick-capture-tools">
                <button
                  type="button"
                  class="tool-chip"
                  :class="{ active: quickCaptureOpenPanel === 'schedule' || quickCaptureForm.start_at || quickCaptureForm.due_date }"
                  @click="toggleQuickCapturePanel('schedule')"
                >
                  <span class="tool-chip-mark">时</span> 时间
                </button>
                <button
                  type="button"
                  class="tool-chip"
                  :class="{ active: quickCaptureOpenPanel === 'duration' || quickCaptureForm.estimated_duration_minutes }"
                  @click="toggleQuickCapturePanel('duration')"
                >
                  <span class="tool-chip-mark">长</span> 时长
                </button>
                <button
                  type="button"
                  class="tool-chip"
                  :class="{ active: quickCaptureOpenPanel === 'goal' || quickCaptureForm.weekly_goal_id }"
                  @click="toggleQuickCapturePanel('goal')"
                >
                  <span class="tool-chip-mark">目</span> 周目标
                </button>
                <button
                  type="button"
                  class="tool-chip"
                  :class="{ active: quickCaptureOpenPanel === 'reminder' || quickCaptureForm.notify_enabled }"
                  @click="toggleQuickCapturePanel('reminder')"
                >
                  <span class="tool-chip-mark">醒</span> 提醒
                </button>
                <button
                  type="button"
                  class="tool-chip"
                  :class="{ active: quickCaptureOpenPanel === 'repeat' || quickCaptureForm.recurrence_rule }"
                  @click="toggleQuickCapturePanel('repeat')"
                >
                  <span class="tool-chip-mark">复</span> 重复
                </button>
                <button
                  type="button"
                  class="tool-chip"
                  :class="{ active: quickCaptureOpenPanel === 'cleanup' || quickCaptureForm.auto_complete_on_overdue }"
                  @click="toggleQuickCapturePanel('cleanup')"
                >
                  <span class="tool-chip-mark">清</span> 清理
                </button>
                <button
                  type="button"
                  class="tool-chip"
                  :class="{ active: quickCaptureOpenPanel === 'tags' || quickCaptureForm.tags_text }"
                  @click="toggleQuickCapturePanel('tags')"
                >
                  <span>#</span> 标签
                </button>
                <button
                  type="button"
                  class="tool-chip"
                  :class="{ active: quickCaptureOpenPanel === 'notes' || quickCaptureForm.description }"
                  @click="toggleQuickCapturePanel('notes')"
                >
                  <span class="tool-chip-mark">记</span> 备注
                </button>
              </div>
            </label>
            <div v-if="quickCaptureMetaSummary.length" class="quick-capture-summary">
              <span
                v-for="item in quickCaptureMetaSummary"
                :key="`quick-capture-summary-${item}`"
                class="quick-capture-summary-chip"
              >
                {{ item }}
              </span>
            </div>
          </div>

          <div v-if="quickCaptureOpenPanel" class="composer-panel quick-capture-detail-panel">
            <template v-if="quickCaptureOpenPanel === 'schedule'">
              <div class="schedule-row">
                <label class="mini-field schedule-mini-field">
                  <span>开始</span>
                  <input v-model="quickCaptureForm.start_at" type="datetime-local" />
                </label>
                <label class="mini-field schedule-mini-field">
                  <span>截止</span>
                  <input v-model="quickCaptureForm.due_date" type="datetime-local" />
                </label>
              </div>
            </template>

            <template v-else-if="quickCaptureOpenPanel === 'duration'">
              <div class="schedule-row">
                <label class="mini-field schedule-mini-field">
                  <span>预计时长</span>
                  <input v-model="quickCaptureForm.estimated_duration_minutes" type="number" min="1" step="5" placeholder="分钟" />
                </label>
              </div>
            </template>

            <template v-else-if="quickCaptureOpenPanel === 'goal'">
              <label class="field-block full">
                <span>周目标</span>
                <select v-model="quickCaptureForm.weekly_goal_id">
                  <option value="">暂不关联</option>
                  <option v-for="goal in currentWeeklyGoals" :key="`quick-goal-${goal.id}`" :value="String(goal.id)">
                    {{ goal.title }}
                  </option>
                </select>
              </label>
            </template>

            <template v-else-if="quickCaptureOpenPanel === 'reminder'">
              <div class="quick-reminder-panel">
                <div class="reminder-topline">
                  <label class="inline-check">
                    <input v-model="quickCaptureForm.notify_enabled" type="checkbox" @change="ensureQuickCaptureNotifyChannels" />
                    <span>{{ quickCaptureForm.notify_enabled ? '已开启提醒' : '不提醒' }}</span>
                  </label>
                </div>
                <template v-if="quickCaptureForm.notify_enabled">
                  <div class="quick-capture-inline-fields">
                    <label class="field-block">
                      <span>提前提醒</span>
                      <input v-model="quickCaptureForm.notify_offset_minutes" type="number" min="0" max="1440" step="5" />
                    </label>
                  </div>
                  <div class="quick-capture-chip-row">
                    <button
                      v-for="channel in getEnabledNotifyChannels()"
                      :key="`quick-capture-channel-${channel}`"
                      type="button"
                      class="quick-capture-chip"
                      :class="{ active: quickCaptureForm.notify_channels.includes(channel) }"
                      @click="toggleQuickCaptureNotifyChannel(channel)"
                    >
                      {{ channel }}
                    </button>
                  </div>
                  <p v-if="!getEnabledNotifyChannels().length" class="settings-inline-note">请先在设置页启用通知组件。</p>
                </template>
              </div>
            </template>

            <template v-else-if="quickCaptureOpenPanel === 'cleanup'">
              <div class="quick-reminder-panel">
                <label class="inline-check">
                  <input v-model="quickCaptureForm.auto_complete_on_overdue" type="checkbox" />
                  <span>{{ quickCaptureForm.auto_complete_on_overdue ? '过期后自动完成' : '过期后保留任务' }}</span>
                </label>
              </div>
            </template>

            <template v-else-if="quickCaptureOpenPanel === 'repeat'">
              <div class="quick-repeat-panel">
                <div class="repeat-row">
                  <div class="repeat-strip">
                    <button
                      v-for="option in recurrenceOptions"
                      :key="`quick-capture-repeat-${option.value || 'none'}`"
                      type="button"
                      class="repeat-chip"
                      :class="{ active: quickCaptureForm.recurrence_rule === option.value }"
                      @click="quickCaptureForm.recurrence_rule = option.value"
                    >
                      <span>{{ option.label }}</span>
                    </button>
                  </div>
                  <div v-if="quickCaptureForm.recurrence_rule" class="repeat-advanced-inline">
                    <label class="mini-field repeat-mini-field">
                      <span>间隔</span>
                      <input v-model="quickCaptureForm.recurrence_interval" type="number" min="1" step="1" />
                    </label>
                    <label class="mini-field repeat-mini-field">
                      <span>截止</span>
                      <input v-model="quickCaptureForm.recurrence_end_at" type="datetime-local" />
                    </label>
                  </div>
                </div>
              </div>
            </template>

            <template v-else-if="quickCaptureOpenPanel === 'tags'">
              <label class="field-block full">
                <span>标签</span>
                <input v-model="quickCaptureForm.tags_text" type="text" placeholder="#work #meeting 或 work, meeting" />
              </label>
            </template>

            <template v-else-if="quickCaptureOpenPanel === 'notes'">
              <label class="field-block full">
                <span>备注</span>
                <textarea v-model="quickCaptureForm.description" rows="2" placeholder="补充说明，可选"></textarea>
              </label>
            </template>
          </div>
        </section>
      </div>
      <div class="modal-actions">
        <button type="button" class="ghost-button compact" :disabled="quickCaptureSubmitting" @click="closeQuickCaptureModal">取消</button>
        <button type="button" class="primary-button compact" :disabled="quickCaptureSubmitting" @click="submitQuickCapture">
          {{ quickCaptureSubmitting ? '创建中...' : '创建任务' }}
        </button>
      </div>
    </div>
  </div>
</template>
