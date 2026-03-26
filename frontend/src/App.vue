<script setup>
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import AuthPage from './components/AuthPage.vue'
import PlanningPage from './components/PlanningPage.vue'
import SettingsPage from './components/SettingsPage.vue'
import TasksPage from './components/TasksPage.vue'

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
  if (!segments.length) {
    return {
      page: 'tasks',
      proposalId: '',
      planningView: 'plans',
      weeklyReportId: '',
      settingsSection: 'task-sources',
    }
  }
  if (segments[0] === 'settings') {
    return {
      page: 'settings',
      proposalId: '',
      planningView: 'plans',
      weeklyReportId: '',
      settingsSection: searchParams.get('section') || 'task-sources',
    }
  }
  if (segments[0] === 'planning') {
    return {
      page: 'planning',
      proposalId: searchParams.get('proposal') || segments[1] || '',
      planningView: searchParams.get('view') === 'weekly' ? 'weekly' : 'plans',
      weeklyReportId: searchParams.get('report') || '',
      settingsSection: 'task-sources',
    }
  }
  return {
    page: 'tasks',
    proposalId: '',
    planningView: 'plans',
    weeklyReportId: '',
    settingsSection: 'task-sources',
  }
}

const taskForm = reactive({
  title: '',
  description: '',
  priority: 'medium',
  estimated_duration_minutes: '',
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

const ui = reactive({
  loading: false,
  authMode: 'login',
  message: '',
  error: '',
  selectedGroupId: '',
  selectedListId: '',
  selectedTag: '',
  selectedTaskId: null,
  page: readRouteStateFromLocation().page,
  planningProposalId: readRouteStateFromLocation().proposalId,
  planningView: readRouteStateFromLocation().planningView,
  weeklyReportId: readRouteStateFromLocation().weeklyReportId,
  settingsSection: readRouteStateFromLocation().settingsSection,
  showCompleted: false,
})

const listGroups = ref([])
const lists = ref([])
const tasks = ref([])
const allTasks = ref([])
const tagCatalog = ref([])
const notifyConfigs = ref([])
const isAuthenticated = computed(() => Boolean(auth.token))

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

function setMessage(message) {
  ui.message = message
  ui.error = ''
}

function setError(message) {
  ui.error = message
  ui.message = ''
}

function syncAuthUrl() {
  const url = new URL(window.location.href)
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
    window.history.replaceState({}, '', `${url.pathname}${url.search}${url.hash}`)
    return
  }

  url.searchParams.delete('view')
  url.searchParams.delete('proposal')
  url.searchParams.delete('report')
  url.searchParams.delete('section')

  if (ui.page === 'planning') {
    url.pathname = '/planning'
    if (ui.planningView === 'weekly') {
      url.searchParams.set('view', 'weekly')
      if (ui.weeklyReportId) {
        url.searchParams.set('report', ui.weeklyReportId)
      }
    } else if (ui.planningProposalId) {
      url.searchParams.set('proposal', ui.planningProposalId)
    }
  } else if (ui.page === 'settings') {
    url.pathname = '/settings'
    if (ui.settingsSection && ui.settingsSection !== 'task-sources') {
      url.searchParams.set('section', ui.settingsSection)
    }
  } else {
    url.pathname = '/'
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
  ui.page = 'tasks'
  ui.planningProposalId = ''
  ui.planningView = 'plans'
  ui.weeklyReportId = ''
  ui.settingsSection = 'task-sources'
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
    throw new Error(data.message || 'Request failed')
  }
  return data
}

async function loadLists() {
  const data = await request('/api/lists')
  lists.value = data
  if (!ui.selectedGroupId && !ui.selectedListId && !ui.selectedTag && !ui.showCompleted && data.length) {
    const inbox = data.find((item) => String(item.name || '').trim().toLowerCase() === 'inbox')
    ui.selectedListId = String((inbox || data[0]).id)
  }
}

async function loadListGroups() {
  listGroups.value = await request('/api/list-groups')
}

async function loadAllTasks() {
  allTasks.value = await request('/api/tasks')
}

async function loadTagCatalog() {
  tagCatalog.value = await request('/api/tags')
}

async function loadNotifyConfigs() {
  notifyConfigs.value = await request('/api/notify-configs')
}

async function loadTasks() {
  let data = [...allTasks.value]
  if (ui.showCompleted) {
    data = data.filter((item) => item.status === 'completed')
  } else {
    if (ui.selectedTag) {
      data = data.filter((item) => Array.isArray(item.tags) && item.tags.includes(ui.selectedTag))
    } else if (ui.selectedGroupId) {
      const groupListIds = new Set(
        lists.value
          .filter((item) => String(item.group_id) === String(ui.selectedGroupId))
          .map((item) => String(item.id)),
      )
      if (!groupListIds.size) {
        tasks.value = []
        ui.selectedTaskId = null
        return
      }
      data = data.filter((item) => groupListIds.has(String(item.list_id)))
    } else if (ui.selectedListId) {
      data = data.filter((item) => String(item.list_id) === String(ui.selectedListId))
    }
  }
  tasks.value = data
  if (!data.find((item) => String(item.id) === String(ui.selectedTaskId))) {
    ui.selectedTaskId = null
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
  await Promise.all([loadListGroups(), loadLists(), loadNotifyConfigs(), loadTagCatalog()])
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
    taskForm.title = ''
    taskForm.description = ''
    taskForm.priority = 'medium'
    taskForm.estimated_duration_minutes = ''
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

function selectList(listId) {
  ui.selectedGroupId = ''
  ui.selectedListId = listId
  ui.selectedTag = ''
  ui.showCompleted = false
  loadTasks().catch((error) => setError(error.message))
}

function selectListGroup(groupId) {
  ui.selectedGroupId = groupId
  ui.selectedListId = ''
  ui.selectedTag = ''
  ui.showCompleted = false
  loadTasks().catch((error) => setError(error.message))
}

function selectTag(tag) {
  ui.selectedTag = tag
  ui.selectedGroupId = ''
  ui.selectedListId = ''
  ui.showCompleted = false
  loadTasks().catch((error) => setError(error.message))
}

function selectCompleted() {
  ui.selectedTag = ''
  ui.selectedGroupId = ''
  ui.selectedListId = ''
  ui.showCompleted = true
  loadTasks().catch((error) => setError(error.message))
}

function selectTask(taskId) {
  ui.selectedTaskId = ui.selectedTaskId === taskId ? null : taskId
}

function logout() {
  clearAuth()
  setMessage('已退出登录')
}

function handlePopState() {
  if (!auth.token) {
    return
  }
  applyPageStateFromUrl()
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
    } catch (error) {
      clearAuth()
      setError('登录态失效，请重新登录')
    }
  }

  window.addEventListener('popstate', handlePopState)
})

onBeforeUnmount(() => {
  window.removeEventListener('popstate', handlePopState)
})

watch(
  [
    () => auth.token,
    () => ui.page,
    () => ui.planningProposalId,
    () => ui.planningView,
    () => ui.weeklyReportId,
    () => ui.settingsSection,
  ],
  () => {
    syncPageUrl()
  },
)
</script>

<template>
  <AuthPage
    v-if="!isAuthenticated"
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
    @open-planning="ui.page = 'planning'"
    @section-change="(section) => { ui.settingsSection = section || 'task-sources' }"
    @configs-updated="handleSettingsChanged"
    @logout="logout"
  />

  <PlanningPage
    v-else-if="ui.page === 'planning'"
    :user="auth.user"
    :token="auth.token"
    :lists="lists"
    :all-tasks="allTasks"
    :initial-proposal-id="ui.planningProposalId"
    :initial-view="ui.planningView"
    :initial-weekly-report-id="ui.weeklyReportId"
    @back="handlePlanningBack"
    @open-settings="ui.page = 'settings'"
    @view-change="(view) => { ui.planningView = view || 'plans' }"
    @proposal-change="(proposalId) => { ui.planningProposalId = proposalId || '' }"
    @weekly-report-change="(reportId) => { ui.weeklyReportId = reportId || '' }"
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
    :selected-group-id="ui.selectedGroupId"
    :selected-list-id="ui.selectedListId"
    :selected-task-id="ui.selectedTaskId"
    :selected-tag="ui.selectedTag"
    :show-completed="ui.showCompleted"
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
    @close-task-detail="ui.selectedTaskId = null"
    @open-planning="(proposalId) => { ui.page = 'planning'; ui.planningView = 'plans'; ui.planningProposalId = proposalId || ''; ui.weeklyReportId = '' }"
    @open-settings="ui.page = 'settings'"
    @logout="logout"
  />
</template>
