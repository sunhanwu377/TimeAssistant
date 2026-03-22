<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import AuthPage from './components/AuthPage.vue'
import SettingsPage from './components/SettingsPage.vue'
import TasksPage from './components/TasksPage.vue'

const apiBase = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, '')

const auth = reactive({
  token: localStorage.getItem('time_assistant_token') || '',
  user: JSON.parse(localStorage.getItem('time_assistant_user') || 'null'),
})

const loginForm = reactive({
  email: 'alice@example.com',
  password: 'secret123',
})

const registerForm = reactive({
  username: '',
  email: '',
  password: '',
})

const taskForm = reactive({
  title: '',
  description: '',
  priority: 'medium',
})

const naturalLanguageForm = reactive({
  text: '下周一上午九点每周例会',
})

const ui = reactive({
  loading: false,
  authMode: 'login',
  message: '',
  error: '',
  selectedListId: '',
  selectedTaskId: null,
  page: 'tasks',
})

const lists = ref([])
const tasks = ref([])
const isAuthenticated = computed(() => Boolean(auth.token))

function setMessage(message) {
  ui.message = message
  ui.error = ''
}

function setError(message) {
  ui.error = message
  ui.message = ''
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
  lists.value = []
  tasks.value = []
  ui.selectedListId = ''
  ui.selectedTaskId = null
  ui.page = 'tasks'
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
  if (!ui.selectedListId && data.length) {
    ui.selectedListId = String(data[0].id)
  }
}

async function loadTasks() {
  const query = ui.selectedListId ? `?list_id=${ui.selectedListId}` : ''
  const data = await request(`/api/tasks${query}`)
  tasks.value = data
  if (data.length && !data.find((item) => String(item.id) === String(ui.selectedTaskId))) {
    ui.selectedTaskId = data[0].id
  }
  if (!data.length) {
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
      name: '默认清单',
      description: '前端首次登录自动创建',
    }),
  })
}

async function hydrateApp() {
  await loadLists()
  await loadTasks()
}

async function handleLogin() {
  ui.loading = true
  try {
    const data = await request('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify(loginForm),
    })
    saveAuth(data.token, data.user)
    await hydrateApp()
    ui.page = 'tasks'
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

async function createTask() {
  if (!taskForm.title) {
    setError('任务标题不能为空')
    return
  }
  ui.loading = true
  try {
    await request('/api/tasks', {
      method: 'POST',
      body: JSON.stringify({
        title: taskForm.title,
        description: taskForm.description,
        priority: taskForm.priority,
        list_id: Number(ui.selectedListId),
      }),
    })
    taskForm.title = ''
    taskForm.description = ''
    taskForm.priority = 'medium'
    await loadLists()
    await loadTasks()
    setMessage('任务已创建')
  } catch (error) {
    setError(error.message)
  } finally {
    ui.loading = false
  }
}

async function createNaturalLanguageTask() {
  if (!ui.selectedListId) {
    setError('请先创建或选择清单')
    return
  }
  ui.loading = true
  try {
    const data = await request('/api/tasks/natural-language', {
      method: 'POST',
      body: JSON.stringify({
        text: naturalLanguageForm.text,
        list_id: Number(ui.selectedListId),
      }),
    })
    await loadLists()
    await loadTasks()
    const recurrenceText = data.parsed.recurrence_rule
      ? `，重复规则：${data.parsed.recurrence_rule}`
      : ''
    setMessage(`自然语言解析成功：${data.parsed.title}${recurrenceText}`)
  } catch (error) {
    setError(error.message)
  } finally {
    ui.loading = false
  }
}

async function createList() {
  ui.loading = true
  try {
    const data = await request('/api/lists', {
      method: 'POST',
      body: JSON.stringify({
        name: `清单 ${lists.value.length + 1}`,
        description: '由前端页面快速创建',
      }),
    })
    ui.selectedListId = String(data.id)
    await loadLists()
    await loadTasks()
    setMessage('清单已创建')
  } catch (error) {
    setError(error.message)
  } finally {
    ui.loading = false
  }
}

async function toggleTask(task) {
  ui.loading = true
  try {
    const endpoint = task.status === 'completed'
      ? `/api/tasks/${task.id}/reopen`
      : `/api/tasks/${task.id}/complete`
    await request(endpoint, {
      method: 'POST',
      body: JSON.stringify({}),
    })
    await loadLists()
    await loadTasks()
    setMessage(task.status === 'completed' ? '任务已重开' : '任务已完成')
  } catch (error) {
    setError(error.message)
  } finally {
    ui.loading = false
  }
}

function selectList(listId) {
  ui.selectedListId = listId
  loadTasks().catch((error) => setError(error.message))
}

function selectTask(taskId) {
  ui.selectedTaskId = taskId
}

function logout() {
  clearAuth()
  setMessage('已退出登录')
}

onMounted(async () => {
  if (auth.token) {
    try {
      await hydrateApp()
    } catch (error) {
      clearAuth()
      setError('登录态失效，请重新登录')
    }
  }
})
</script>

<template>
  <AuthPage
    v-if="!isAuthenticated"
    :auth-mode="ui.authMode"
    :login-form="loginForm"
    :register-form="registerForm"
    :loading="ui.loading"
    :message="ui.message"
    :error="ui.error"
    @switch-mode="ui.authMode = $event"
    @login="handleLogin"
    @register="handleRegister"
  />

  <SettingsPage
    v-else-if="ui.page === 'settings'"
    :user="auth.user"
    @back="ui.page = 'tasks'"
    @logout="logout"
  />

  <TasksPage
    v-else
    :user="auth.user"
    :lists="lists"
    :tasks="tasks"
    :selected-list-id="ui.selectedListId"
    :selected-task-id="ui.selectedTaskId"
    :task-form="taskForm"
    :natural-language-form="naturalLanguageForm"
    :loading="ui.loading"
    :message="ui.message"
    :error="ui.error"
    @select-list="selectList"
    @select-task="selectTask"
    @create-list="createList"
    @create-task="createTask"
    @create-natural-language-task="createNaturalLanguageTask"
    @toggle-task="toggleTask"
    @open-settings="ui.page = 'settings'"
    @logout="logout"
  />
</template>
