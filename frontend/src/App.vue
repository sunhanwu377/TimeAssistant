<script setup>
import { computed, onMounted, reactive, ref } from 'vue'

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
})

const lists = ref([])
const tasks = ref([])
const health = ref(null)

const selectedList = computed(() => {
  return lists.value.find((item) => String(item.id) === String(ui.selectedListId)) || null
})

const pendingTasks = computed(() => tasks.value.filter((item) => item.status !== 'completed'))
const completedTasks = computed(() => tasks.value.filter((item) => item.status === 'completed'))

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

async function loadHealth() {
  try {
    health.value = await request('/health', { headers: {} })
  } catch (error) {
    health.value = { status: 'error', version: '-' }
  }
}

async function loadLists() {
  const data = await request('/api/lists')
  lists.value = data
  if (!ui.selectedListId && data.length) {
    ui.selectedListId = String(data[0].id)
  }
}

async function loadTasks() {
  if (!ui.selectedListId) {
    tasks.value = []
    return
  }
  const data = await request(`/api/tasks?list_id=${ui.selectedListId}`)
  tasks.value = data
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
    setMessage(`注册成功：${data.user.username}`)
  } catch (error) {
    setError(error.message)
  } finally {
    ui.loading = false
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

async function createTask() {
  if (!ui.selectedListId) {
    setError('请先创建或选择清单')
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
    const endpoint =
      task.status === 'completed'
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

function logout() {
  clearAuth()
  setMessage('已退出登录')
}

onMounted(async () => {
  await loadHealth()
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
  <div class="app-shell">
    <div class="ambient ambient-left"></div>
    <div class="ambient ambient-right"></div>

    <header class="hero">
      <div>
        <p class="eyebrow">TimeAssistant Web</p>
        <h1>前后端分离的任务面板</h1>
        <p class="hero-copy">
          一个简洁的 Vue 页面，直接连接 Flask API，覆盖登录、清单、任务管理和自然语言建任务。
        </p>
      </div>
      <div class="status-card">
        <span class="status-label">服务状态</span>
        <strong>{{ health?.status || 'loading' }}</strong>
        <span class="status-meta">version {{ health?.version || '-' }}</span>
      </div>
    </header>

    <main class="layout">
      <section class="panel auth-panel">
        <div class="panel-head">
          <h2>账户</h2>
          <div class="mode-switch">
            <button
              :class="{ active: ui.authMode === 'login' }"
              @click="ui.authMode = 'login'"
            >
              登录
            </button>
            <button
              :class="{ active: ui.authMode === 'register' }"
              @click="ui.authMode = 'register'"
            >
              注册
            </button>
          </div>
        </div>

        <template v-if="!auth.token">
          <form v-if="ui.authMode === 'login'" class="stack" @submit.prevent="handleLogin">
            <label>
              <span>邮箱</span>
              <input v-model="loginForm.email" type="email" placeholder="alice@example.com" />
            </label>
            <label>
              <span>密码</span>
              <input v-model="loginForm.password" type="password" placeholder="请输入密码" />
            </label>
            <button class="primary-button" :disabled="ui.loading">登录</button>
          </form>

          <form v-else class="stack" @submit.prevent="handleRegister">
            <label>
              <span>用户名</span>
              <input v-model="registerForm.username" type="text" placeholder="请输入用户名" />
            </label>
            <label>
              <span>邮箱</span>
              <input v-model="registerForm.email" type="email" placeholder="请输入邮箱" />
            </label>
            <label>
              <span>密码</span>
              <input v-model="registerForm.password" type="password" placeholder="至少 8 位" />
            </label>
            <button class="primary-button" :disabled="ui.loading">注册并进入</button>
          </form>
        </template>

        <template v-else>
          <div class="account-card">
            <p class="account-name">{{ auth.user?.username }}</p>
            <p class="account-email">{{ auth.user?.email }}</p>
            <button class="ghost-button" @click="logout">退出登录</button>
          </div>
        </template>

        <p v-if="ui.message" class="feedback success">{{ ui.message }}</p>
        <p v-if="ui.error" class="feedback error">{{ ui.error }}</p>
      </section>

      <section class="panel workspace-panel">
        <div class="panel-head">
          <h2>工作区</h2>
          <button class="ghost-button" :disabled="!auth.token || ui.loading" @click="createList">
            新建清单
          </button>
        </div>

        <div class="workspace-grid">
          <aside class="sidebar">
            <div class="sidebar-block">
              <p class="section-label">清单</p>
              <select
                v-model="ui.selectedListId"
                class="list-select"
                :disabled="!auth.token || !lists.length"
                @change="loadTasks"
              >
                <option disabled value="">请选择清单</option>
                <option v-for="item in lists" :key="item.id" :value="String(item.id)">
                  {{ item.name }} · {{ item.pending_task_count }}/{{ item.task_count }}
                </option>
              </select>
            </div>

            <div v-if="selectedList" class="sidebar-block stat-box">
              <p class="section-label">当前清单</p>
              <strong>{{ selectedList.name }}</strong>
              <span>待办 {{ selectedList.pending_task_count }}</span>
              <span>完成率 {{ Math.round((selectedList.completion_rate || 0) * 100) }}%</span>
            </div>
          </aside>

          <div class="content">
            <div class="composer-grid">
              <form class="stack card-surface" @submit.prevent="createTask">
                <div class="form-head">
                  <h3>普通建任务</h3>
                  <span>适合结构化录入</span>
                </div>
                <label>
                  <span>标题</span>
                  <input v-model="taskForm.title" type="text" placeholder="例如：整理周报" />
                </label>
                <label>
                  <span>描述</span>
                  <textarea v-model="taskForm.description" rows="4" placeholder="补充一些背景信息"></textarea>
                </label>
                <label>
                  <span>优先级</span>
                  <select v-model="taskForm.priority">
                    <option value="low">low</option>
                    <option value="medium">medium</option>
                    <option value="high">high</option>
                    <option value="q1">q1</option>
                    <option value="q2">q2</option>
                    <option value="q3">q3</option>
                    <option value="q4">q4</option>
                  </select>
                </label>
                <button class="primary-button" :disabled="!auth.token || ui.loading || !taskForm.title">
                  创建任务
                </button>
              </form>

              <form class="stack card-surface alt-surface" @submit.prevent="createNaturalLanguageTask">
                <div class="form-head">
                  <h3>自然语言建任务</h3>
                  <span>直接写“下周一上午九点每周例会”</span>
                </div>
                <label>
                  <span>文本</span>
                  <textarea
                    v-model="naturalLanguageForm.text"
                    rows="6"
                    placeholder="例如：今天下午三点完成代码开发"
                  ></textarea>
                </label>
                <button class="primary-button" :disabled="!auth.token || ui.loading || !naturalLanguageForm.text">
                  解析并创建
                </button>
              </form>
            </div>

            <div class="task-columns">
              <section class="task-column">
                <div class="column-head">
                  <h3>待办</h3>
                  <span>{{ pendingTasks.length }}</span>
                </div>
                <div v-if="pendingTasks.length" class="task-list">
                  <article v-for="task in pendingTasks" :key="task.id" class="task-card">
                    <div class="task-main">
                      <strong>{{ task.title }}</strong>
                      <p>{{ task.description || '无描述' }}</p>
                      <div class="task-meta">
                        <span>{{ task.priority }}</span>
                        <span v-if="task.start_at">{{ task.start_at }}</span>
                        <span v-if="task.recurrence_rule">repeat: {{ task.recurrence_rule }}</span>
                      </div>
                    </div>
                    <button class="ghost-button" @click="toggleTask(task)">完成</button>
                  </article>
                </div>
                <p v-else class="empty-text">还没有待办任务。</p>
              </section>

              <section class="task-column muted-column">
                <div class="column-head">
                  <h3>已完成</h3>
                  <span>{{ completedTasks.length }}</span>
                </div>
                <div v-if="completedTasks.length" class="task-list">
                  <article v-for="task in completedTasks" :key="task.id" class="task-card compact">
                    <div class="task-main">
                      <strong>{{ task.title }}</strong>
                      <p>{{ task.completed_at || '已完成' }}</p>
                    </div>
                    <button class="ghost-button" @click="toggleTask(task)">重开</button>
                  </article>
                </div>
                <p v-else class="empty-text">完成的任务会显示在这里。</p>
              </section>
            </div>
          </div>
        </div>
      </section>
    </main>
  </div>
</template>
