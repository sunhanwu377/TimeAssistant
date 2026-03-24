<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import AppRail from './AppRail.vue'
import AppMobileTopbar from './AppMobileTopbar.vue'

const apiBase = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, '')

const props = defineProps({
  user: {
    type: Object,
    default: null,
  },
  token: {
    type: String,
    default: '',
  },
  lists: {
    type: Array,
    default: () => [],
  },
})

const emit = defineEmits(['back', 'logout', 'configs-updated'])

const sections = [
  { id: 'task-sources', label: '任务源' },
  { id: 'notify', label: '通知组件' },
  { id: 'account', label: '账号设置' },
  { id: 'llm', label: 'LLM 设置' },
]

const activeSection = ref('task-sources')
const activeSourceProvider = ref('todoist')
const loading = ref(false)
const saving = ref(false)
const syncingSourceId = ref(null)
const message = ref('')
const error = ref('')

const taskSources = ref([])
const accountForm = reactive({
  username: '',
  email: '',
  timezone: 'Asia/Shanghai',
})

const passwordForm = reactive({
  current_password: '',
  new_password: '',
  confirm_password: '',
})

const barkForm = reactive({
  enabled: false,
  base_url: 'https://api.day.app',
  device_key: '',
  device_key_masked: '',
  username: '',
  password: '',
  has_password: false,
})

const emailForm = reactive({
  enabled: false,
  host: '',
  port: 587,
  username: '',
  password: '',
  has_password: false,
  sender: '',
  recipients_text: '',
  use_tls: true,
})

const gotifyForm = reactive({
  enabled: false,
  base_url: '',
  token: '',
  token_masked: '',
  priority: 5,
})

const todoistForm = reactive({
  id: null,
  name: 'Todoist',
  enabled: false,
  list_id: '',
  token: '',
  token_masked: '',
  project_id: '',
  sync_interval_minutes: 5,
  default_tags_text: '',
  last_synced_at: '',
  last_error: '',
})

const memosForm = reactive({
  id: null,
  name: 'Memos',
  enabled: false,
  list_id: '',
  webhook_url: '',
  endpoint_token_masked: '',
  default_tags_text: '',
  secret: '',
  secret_masked: '',
  last_synced_at: '',
  last_error: '',
})

const llmForm = reactive({
  enabled: false,
  provider: 'openai_compatible',
  model_name: 'gpt-4.1-mini',
  api_base: 'https://api.openai.com/v1',
  api_key: '',
  has_api_key: false,
  summary_prompt: '',
})

const sourceMeta = {
  todoist: {
    provider: 'todoist',
    title: 'Todoist',
    caption: '双向同步',
    tone: 'todo',
    description: '支持手动拉取 Todoist 任务，并把 TimeAssistant 中的创建、更新、完成、重开同步回 Todoist。',
  },
  memos: {
    provider: 'memos',
    title: 'Memos',
    caption: '单向导入',
    tone: 'webhook',
    description: '通过回调把 Memos 清单项导入到 TimeAssistant 指定清单。',
  },
}

const sectionMeta = computed(() => {
  if (activeSection.value === 'task-sources') {
    return {
      title: '任务源',
      description: '统一管理任务来源、同步模式和同步状态。第二阶段已接入 Todoist 与 Memos，两者共用同一套来源管理视图。',
      bullets: [
        'Todoist 支持手动同步与双向状态回写。',
        'Memos 保持 Webhook 单向导入。',
        '任务页面会显示任务来源，便于区分外部任务与本地任务。',
      ],
    }
  }
  if (activeSection.value === 'notify') {
    return {
      title: '通知组件',
      description: '启用 Bark、邮箱、Gotify 等提醒通道，并把配置安全保存到数据库。',
      bullets: [
        '通知配置与任务来源分开管理，职责更清晰。',
        '通知组件只负责提醒，不参与任务同步。',
        '任务详情页会根据启用的通知组件动态显示通道选项。',
      ],
    }
  }
  if (activeSection.value === 'account') {
    return {
      title: '账号设置',
      description: '管理当前账号基础信息与密码。',
      bullets: [
        '用户名和邮箱仍为只读展示。',
        '密码修改需要验证当前密码。',
      ],
    }
  }
  return {
    title: 'LLM 设置',
    description: '管理模型、Base URL、API Key 与摘要提示词。',
    bullets: [
      '接口密钥更新时支持留空保留旧值。',
      '后续可继续接摘要、规划建议等能力。',
    ],
  }
})

const enabledTaskSourceCount = computed(() => taskSources.value.filter((item) => item.enabled).length)
const enabledNotifyProviderCount = computed(() => {
  return [barkForm.enabled, emailForm.enabled, gotifyForm.enabled].filter(Boolean).length
})
const configuredNotifyProviderCount = computed(() => {
  let count = 0
  if (barkForm.device_key || barkForm.device_key_masked) {
    count += 1
  }
  if (emailForm.host || emailForm.username || emailForm.sender || emailForm.recipients_text) {
    count += 1
  }
  if (gotifyForm.base_url || gotifyForm.token || gotifyForm.token_masked) {
    count += 1
  }
  return count
})
const selectedSectionLabel = computed(() => sections.find((item) => item.id === activeSection.value)?.label || '设置')
const taskSourceCards = computed(() => {
  return ['todoist', 'memos'].map((provider) => {
    const existing = taskSources.value.find((item) => item.provider === provider) || null
    const meta = sourceMeta[provider]
    return {
      ...meta,
      id: existing?.id || null,
      enabled: Boolean(existing?.enabled),
      connected: Boolean(existing),
      last_synced_at: existing?.last_synced_at || '',
      last_error: existing?.last_error || '',
    }
  })
})
const taskSourceOverview = computed(() => ([
  { label: '已启用任务源', value: String(enabledTaskSourceCount.value) },
  { label: '已配置来源', value: String(taskSources.value.length) },
  { label: '双向来源', value: String(taskSources.value.filter((item) => item.sync_mode === 'bidirectional').length) },
]))
const notifyOverview = computed(() => ([
  { label: '已启用组件', value: String(enabledNotifyProviderCount.value) },
  { label: '已配置组件', value: String(configuredNotifyProviderCount.value) },
  { label: '默认通道数', value: String(enabledNotifyProviderCount.value) },
]))
const accountOverview = computed(() => ([
  { label: '用户名', value: accountForm.username || '未设置' },
  { label: '邮箱', value: accountForm.email || '未设置' },
  { label: '时区', value: accountForm.timezone || '未设置' },
]))
const llmOverview = computed(() => ([
  { label: '状态', value: llmForm.enabled ? '已启用' : '未启用' },
  { label: '提供方', value: llmForm.provider || '未设置' },
  { label: '模型', value: llmForm.model_name || '未设置' },
]))
const sectionOverview = computed(() => {
  if (activeSection.value === 'task-sources') {
    return taskSourceOverview.value
  }
  if (activeSection.value === 'notify') {
    return notifyOverview.value
  }
  if (activeSection.value === 'account') {
    return accountOverview.value
  }
  return llmOverview.value
})

function setMessage(text) {
  message.value = text
  error.value = ''
}

function setError(text) {
  error.value = text
  message.value = ''
}

async function request(path, options = {}) {
  const headers = {
    'Content-Type': 'application/json',
    ...(options.headers || {}),
  }
  if (props.token) {
    headers.Authorization = `Bearer ${props.token}`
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

function normalizeTagsText(values) {
  if (!Array.isArray(values)) {
    return ''
  }
  return values.join(', ')
}

function hydrateTaskSourceForms() {
  const todoist = taskSources.value.find((item) => item.provider === 'todoist') || null
  todoistForm.id = todoist?.id || null
  todoistForm.name = todoist?.name || 'Todoist'
  todoistForm.enabled = Boolean(todoist?.enabled)
  todoistForm.list_id = todoist?.list_id ? String(todoist.list_id) : (props.lists[0] ? String(props.lists[0].id) : '')
  todoistForm.token = ''
  todoistForm.token_masked = todoist?.auth_config?.token || todoist?.config?.token || ''
  todoistForm.project_id = todoist?.sync_config?.project_id ? String(todoist.sync_config.project_id) : ''
  todoistForm.sync_interval_minutes = Number(todoist?.sync_config?.sync_interval_minutes || 5)
  todoistForm.default_tags_text = normalizeTagsText(todoist?.sync_config?.default_tags)
  todoistForm.last_synced_at = todoist?.last_synced_at || ''
  todoistForm.last_error = todoist?.last_error || ''

  const memos = taskSources.value.find((item) => item.provider === 'memos') || null
  memosForm.id = memos?.id || null
  memosForm.name = memos?.name || 'Memos'
  memosForm.enabled = Boolean(memos?.enabled)
  memosForm.list_id = memos?.list_id ? String(memos.list_id) : (props.lists[0] ? String(props.lists[0].id) : '')
  memosForm.webhook_url = memos?.webhook_url || ''
  memosForm.endpoint_token_masked = memos?.endpoint_token_masked || ''
  memosForm.default_tags_text = normalizeTagsText(memos?.sync_config?.default_tags || memos?.config?.default_tags)
  memosForm.secret = ''
  memosForm.secret_masked = memos?.auth_config?.secret || memos?.config?.secret || ''
  memosForm.last_synced_at = memos?.last_synced_at || ''
  memosForm.last_error = memos?.last_error || ''
}

async function loadTaskSourceProviders() {
  await request('/api/task-sources/providers')
}

async function loadTaskSources() {
  taskSources.value = await request('/api/task-sources')
  hydrateTaskSourceForms()
}

async function loadBarkConfig() {
  try {
    const data = await request('/api/notify-configs/bark')
    barkForm.enabled = data.enabled
    barkForm.base_url = data.config.base_url || 'https://api.day.app'
    barkForm.device_key = ''
    barkForm.device_key_masked = data.config.device_key || ''
    barkForm.username = data.config.username || ''
    barkForm.password = ''
    barkForm.has_password = Boolean(data.config.password)
  } catch (err) {
    if (String(err.message).includes('not found')) {
      barkForm.enabled = false
      barkForm.base_url = 'https://api.day.app'
      barkForm.device_key = ''
      barkForm.device_key_masked = ''
      barkForm.username = ''
      barkForm.password = ''
      barkForm.has_password = false
      return
    }
    throw err
  }
}

async function loadEmailConfig() {
  try {
    const data = await request('/api/notify-configs/email')
    emailForm.enabled = data.enabled
    emailForm.host = data.config.host || ''
    emailForm.port = Number(data.config.port || 587)
    emailForm.username = data.config.username || ''
    emailForm.password = ''
    emailForm.has_password = Boolean(data.config.password)
    emailForm.sender = data.config.sender || ''
    emailForm.recipients_text = Array.isArray(data.config.recipients)
      ? data.config.recipients.join(', ')
      : ''
    emailForm.use_tls = data.config.use_tls !== false
  } catch (err) {
    if (String(err.message).includes('not found')) {
      emailForm.enabled = false
      emailForm.host = ''
      emailForm.port = 587
      emailForm.username = ''
      emailForm.password = ''
      emailForm.has_password = false
      emailForm.sender = ''
      emailForm.recipients_text = ''
      emailForm.use_tls = true
      return
    }
    throw err
  }
}

async function loadGotifyConfig() {
  try {
    const data = await request('/api/notify-configs/gotify')
    gotifyForm.enabled = data.enabled
    gotifyForm.base_url = data.config.base_url || ''
    gotifyForm.token = ''
    gotifyForm.token_masked = data.config.token || ''
    gotifyForm.priority = Number(data.config.priority || 5)
  } catch (err) {
    if (String(err.message).includes('not found')) {
      gotifyForm.enabled = false
      gotifyForm.base_url = ''
      gotifyForm.token = ''
      gotifyForm.token_masked = ''
      gotifyForm.priority = 5
      return
    }
    throw err
  }
}

async function loadLlmConfig() {
  try {
    const data = await request('/api/llm-config')
    llmForm.enabled = data.enabled
    llmForm.provider = data.provider || 'openai_compatible'
    llmForm.model_name = data.model_name || 'gpt-4.1-mini'
    llmForm.api_base = data.api_base || 'https://api.openai.com/v1'
    llmForm.api_key = ''
    llmForm.has_api_key = Boolean(data.has_api_key)
    llmForm.summary_prompt = data.config.summary_prompt || ''
  } catch (err) {
    if (String(err.message).includes('not found')) {
      llmForm.enabled = false
      llmForm.provider = 'openai_compatible'
      llmForm.model_name = 'gpt-4.1-mini'
      llmForm.api_base = 'https://api.openai.com/v1'
      llmForm.api_key = ''
      llmForm.has_api_key = false
      llmForm.summary_prompt = ''
      return
    }
    throw err
  }
}

async function hydrateSettings() {
  loading.value = true
  try {
    accountForm.username = props.user?.username || ''
    accountForm.email = props.user?.email || ''
    await Promise.all([
      loadTaskSourceProviders(),
      loadTaskSources(),
      loadBarkConfig(),
      loadEmailConfig(),
      loadGotifyConfig(),
      loadLlmConfig(),
    ])
  } catch (err) {
    setError(err.message)
  } finally {
    loading.value = false
  }
}

async function saveTaskSource(provider) {
  const isTodoist = provider === 'todoist'
  const form = isTodoist ? todoistForm : memosForm
  if (!form.list_id) {
    setError('请先选择一个接收清单')
    return
  }

  const payload = {
    name: form.name || sourceMeta[provider].title,
    enabled: form.enabled,
    list_id: Number(form.list_id),
    sync_config: {},
  }

  if (isTodoist) {
    const tags = todoistForm.default_tags_text
      .split(',')
      .map((item) => item.trim())
      .filter(Boolean)
    payload.sync_config = {
      project_id: todoistForm.project_id ? Number(todoistForm.project_id) : null,
      sync_interval_minutes: Number(todoistForm.sync_interval_minutes || 5),
      default_tags: tags,
    }
    if (todoistForm.token) {
      payload.auth_config = { token: todoistForm.token }
    }
  } else {
    const tags = memosForm.default_tags_text
      .split(',')
      .map((item) => item.trim())
      .filter(Boolean)
    payload.sync_config = { default_tags: tags }
    if (memosForm.secret) {
      payload.auth_config = { secret: memosForm.secret }
    }
  }

  saving.value = true
  try {
    if (form.id) {
      await request(`/api/task-sources/${form.id}`, {
        method: 'PATCH',
        body: JSON.stringify(payload),
      })
    } else {
      await request('/api/task-sources', {
        method: 'POST',
        body: JSON.stringify({
          provider,
          ...payload,
        }),
      })
    }
    await loadTaskSources()
    emit('configs-updated')
    setMessage(`${sourceMeta[provider].title} 任务源已保存`)
  } catch (err) {
    setError(err.message)
  } finally {
    saving.value = false
  }
}

async function syncTaskSource(provider) {
  if (provider === 'memos') {
    setMessage('Memos 通过 Webhook 被动接收事件，不支持手动同步。')
    return
  }
  const form = provider === 'todoist' ? todoistForm : memosForm
  if (!form.id) {
    setError('请先保存任务源，再执行同步')
    return
  }

  syncingSourceId.value = form.id
  try {
    const data = await request(`/api/task-sources/${form.id}/sync`, {
      method: 'POST',
    })
    await loadTaskSources()
    setMessage(`${sourceMeta[provider].title} 同步完成，本次处理 ${Array.isArray(data.tasks) ? data.tasks.length : 0} 个任务`)
  } catch (err) {
    setError(err.message)
  } finally {
    syncingSourceId.value = null
  }
}

async function saveBarkConfig() {
  saving.value = true
  try {
    await request('/api/notify-configs/bark', {
      method: 'PUT',
      body: JSON.stringify({
        enabled: barkForm.enabled,
        config: {
          base_url: barkForm.base_url,
          device_key: barkForm.device_key,
          username: barkForm.username,
          password: barkForm.password,
        },
      }),
    })
    await loadBarkConfig()
    emit('configs-updated')
    setMessage('Bark 配置已保存')
  } catch (err) {
    setError(err.message)
  } finally {
    saving.value = false
  }
}

async function saveEmailConfig() {
  saving.value = true
  try {
    const recipients = emailForm.recipients_text
      .split(',')
      .map((item) => item.trim())
      .filter(Boolean)
    await request('/api/notify-configs/email', {
      method: 'PUT',
      body: JSON.stringify({
        enabled: emailForm.enabled,
        config: {
          host: emailForm.host,
          port: Number(emailForm.port || 587),
          username: emailForm.username,
          password: emailForm.password,
          sender: emailForm.sender,
          recipients,
          use_tls: emailForm.use_tls,
        },
      }),
    })
    await loadEmailConfig()
    emit('configs-updated')
    setMessage('邮箱通知配置已保存')
  } catch (err) {
    setError(err.message)
  } finally {
    saving.value = false
  }
}

async function saveGotifyConfig() {
  saving.value = true
  try {
    await request('/api/notify-configs/gotify', {
      method: 'PUT',
      body: JSON.stringify({
        enabled: gotifyForm.enabled,
        config: {
          base_url: gotifyForm.base_url,
          token: gotifyForm.token,
          priority: Number(gotifyForm.priority || 5),
        },
      }),
    })
    await loadGotifyConfig()
    emit('configs-updated')
    setMessage('Gotify 配置已保存')
  } catch (err) {
    setError(err.message)
  } finally {
    saving.value = false
  }
}

async function changePassword() {
  if (!passwordForm.current_password || !passwordForm.new_password || !passwordForm.confirm_password) {
    setError('请完整填写当前密码、新密码和确认密码')
    return
  }
  if (passwordForm.new_password.length < 8) {
    setError('新密码至少需要 8 位')
    return
  }
  if (passwordForm.new_password !== passwordForm.confirm_password) {
    setError('两次输入的新密码不一致')
    return
  }

  saving.value = true
  try {
    await request('/api/auth/change-password', {
      method: 'POST',
      body: JSON.stringify({
        current_password: passwordForm.current_password,
        new_password: passwordForm.new_password,
      }),
    })
    passwordForm.current_password = ''
    passwordForm.new_password = ''
    passwordForm.confirm_password = ''
    setMessage('密码已更新')
  } catch (err) {
    setError(err.message)
  } finally {
    saving.value = false
  }
}

async function saveLlmConfig() {
  saving.value = true
  try {
    await request('/api/llm-config', {
      method: 'PUT',
      body: JSON.stringify({
        enabled: llmForm.enabled,
        provider: llmForm.provider,
        model_name: llmForm.model_name,
        api_base: llmForm.api_base,
        api_key: llmForm.api_key,
        config: {
          summary_prompt: llmForm.summary_prompt,
        },
      }),
    })
    await loadLlmConfig()
    setMessage('LLM 配置已保存')
  } catch (err) {
    setError(err.message)
  } finally {
    saving.value = false
  }
}

onMounted(() => {
  hydrateSettings()
})

function parseDateTimeText(value) {
  if (!value) {
    return null
  }
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? null : date
}

function formatDateTimeLabel(value) {
  const date = parseDateTimeText(value)
  if (!date) {
    return ''
  }
  return date.toLocaleString('zh-CN', {
    month: 'numeric',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}

function getTodoistNextSyncTime() {
  if (!todoistForm.enabled || !todoistForm.id) {
    return '未启用自动同步'
  }
  const interval = Math.max(1, Number(todoistForm.sync_interval_minutes || 5))
  const lastSyncedAt = parseDateTimeText(todoistForm.last_synced_at)
  if (!lastSyncedAt) {
    return `保存后按 ${interval} 分钟间隔自动同步`
  }
  const nextTime = new Date(lastSyncedAt.getTime() + (interval * 60000))
  return formatDateTimeLabel(nextTime.toISOString())
}
</script>

<template>
  <main class="settings-workspace">
    <AppRail
      rail-class="settings-rail"
      current-page="settings"
      @navigate-home="emit('back')"
      @open-settings="activeSection = 'task-sources'"
      @logout="emit('logout')"
    />

    <AppMobileTopbar
      current-page="settings"
      :title="selectedSectionLabel"
      subtitle="设置"
      leading-label="任务"
      leading-icon="home-color"
      @leading-click="emit('back')"
      @navigate-home="emit('back')"
      @open-settings="activeSection = 'task-sources'"
      @logout="emit('logout')"
    />

    <aside class="settings-nav-pane">
      <div class="settings-brand settings-brand-vertical">
        <BrandLogo label="TimeAssistant" :size="28" />
        <p>设置</p>
      </div>

      <div class="settings-sidebar-group settings-sidebar-nav">
        <p class="settings-nav-label">设置项</p>
        <button
          v-for="section in sections"
          :key="section.id"
          type="button"
          class="settings-sidebar-item"
          :class="{ active: activeSection === section.id }"
          @click="activeSection = section.id"
        >
          <span>{{ section.label }}</span>
        </button>
      </div>

      <div class="settings-sidebar-group settings-sidebar-actions">
        <p class="settings-nav-label">当前说明</p>
        <p class="settings-nav-description">{{ sectionMeta.description }}</p>
      </div>
    </aside>

    <section class="settings-content-pane">
      <div class="settings-detail-head">
        <div>
          <p class="settings-panel-label">{{ selectedSectionLabel }}</p>
          <h1>{{ sectionMeta.title }}</h1>
        </div>
        <p v-if="loading" class="settings-inline-note">正在加载配置...</p>
      </div>

      <p v-if="message" class="feedback success slim">{{ message }}</p>
      <p v-if="error" class="feedback error slim">{{ error }}</p>

      <article class="settings-overview-strip">
        <div class="settings-overview-main">
          <h2>{{ sectionMeta.title }}</h2>
          <p>{{ sectionMeta.description }}</p>
        </div>
        <div class="settings-overview-stats">
          <div v-for="item in sectionOverview" :key="item.label" class="settings-overview-stat">
            <span>{{ item.label }}</span>
            <strong>{{ item.value }}</strong>
          </div>
        </div>
      </article>

      <article v-if="activeSection === 'task-sources'" class="settings-panel active-panel">
        <div class="source-card-grid">
          <button
            v-for="card in taskSourceCards"
            :key="card.provider"
            type="button"
            class="source-hero-card"
            :class="[`tone-${card.tone}`, { active: activeSourceProvider === card.provider }]"
            @click="activeSourceProvider = card.provider"
          >
            <div class="source-hero-card-top">
              <span class="settings-panel-label">{{ card.caption }}</span>
              <span class="source-status-chip" :class="{ connected: card.connected, enabled: card.enabled }">
                {{ card.connected ? (card.enabled ? '已启用' : '已配置') : '未配置' }}
              </span>
            </div>
            <strong>{{ card.title }}</strong>
            <p>{{ card.description }}</p>
            <small v-if="card.last_synced_at">最近同步：{{ card.last_synced_at }}</small>
            <small v-else>尚未同步</small>
          </button>
        </div>

        <section v-if="activeSourceProvider === 'todoist'" class="settings-panel source-editor-panel">
          <div class="settings-panel-head">
            <div>
              <p class="settings-panel-label">Todoist</p>
              <h2>Todoist 双向任务源</h2>
            </div>
            <div class="settings-inline-row">
              <button
                type="button"
                class="ghost-button compact"
                :disabled="syncingSourceId === todoistForm.id || !todoistForm.id"
                @click="syncTaskSource('todoist')"
              >
                {{ syncingSourceId === todoistForm.id ? '同步中...' : '立即同步' }}
              </button>
              <button type="button" class="primary-button compact" :disabled="saving" @click="saveTaskSource('todoist')">保存任务源</button>
            </div>
          </div>

          <div class="settings-feature-grid">
            <label class="settings-toggle-card full">
              <div>
                <strong>启用 Todoist</strong>
                <p>保存后可手动拉取 Todoist 任务，且本地状态变更会回写到 Todoist。</p>
              </div>
              <input v-model="todoistForm.enabled" type="checkbox" />
            </label>
            <label class="settings-field">
              <span>显示名称</span>
              <input v-model="todoistForm.name" type="text" placeholder="例如：Work Todoist" />
            </label>
            <label class="settings-field">
              <span>接收清单</span>
              <select v-model="todoistForm.list_id">
                <option value="">请选择清单</option>
                <option v-for="list in lists" :key="list.id" :value="String(list.id)">{{ list.name }}</option>
              </select>
            </label>
            <label class="settings-field full">
              <span>访问令牌</span>
              <input
                v-model="todoistForm.token"
                type="password"
                :placeholder="todoistForm.token_masked || '输入 Todoist 访问令牌'"
              />
            </label>
            <label class="settings-field">
              <span>项目 ID</span>
              <input v-model="todoistForm.project_id" type="number" min="1" placeholder="可选，限制同步指定项目" />
            </label>
            <label class="settings-field">
              <span>自动同步间隔</span>
              <input v-model="todoistForm.sync_interval_minutes" type="number" min="1" step="1" placeholder="默认 5 分钟" />
            </label>
            <label class="settings-field">
              <span>默认标签</span>
              <input v-model="todoistForm.default_tags_text" type="text" placeholder="多个标签用逗号分隔" />
            </label>
            <label class="settings-field full readonly-field">
              <span>最近同步时间</span>
              <input :value="todoistForm.last_synced_at || '尚未同步'" type="text" readonly />
            </label>
            <label class="settings-field full readonly-field">
              <span>下次预计同步时间</span>
              <input :value="getTodoistNextSyncTime()" type="text" readonly />
            </label>
            <label class="settings-field full readonly-field">
              <span>最近错误</span>
              <input :value="todoistForm.last_error || '无'" type="text" readonly />
            </label>
          </div>
        </section>

        <section v-else class="settings-panel source-editor-panel">
          <div class="settings-panel-head">
            <div>
              <p class="settings-panel-label">Memos</p>
              <h2>Memos 任务源</h2>
            </div>
            <div class="settings-inline-row">
              <button
                type="button"
                class="ghost-button compact"
                :disabled="true"
                @click="syncTaskSource('memos')"
              >
                回调被动接收
              </button>
              <button type="button" class="primary-button compact" :disabled="saving" @click="saveTaskSource('memos')">保存任务源</button>
            </div>
          </div>

          <div class="settings-feature-grid">
            <label class="settings-toggle-card full">
              <div>
                <strong>启用 Memos</strong>
                <p>通过回调地址接收 Memos Checklist 变化，并导入到目标清单。</p>
              </div>
              <input v-model="memosForm.enabled" type="checkbox" />
            </label>
            <label class="settings-field">
              <span>显示名称</span>
              <input v-model="memosForm.name" type="text" placeholder="例如：Team Memos" />
            </label>
            <label class="settings-field">
              <span>接收清单</span>
              <select v-model="memosForm.list_id">
                <option value="">请选择清单</option>
                <option v-for="list in lists" :key="list.id" :value="String(list.id)">{{ list.name }}</option>
              </select>
            </label>
            <label class="settings-field full">
              <span>默认标签</span>
              <input v-model="memosForm.default_tags_text" type="text" placeholder="多个标签用逗号分隔" />
            </label>
            <label class="settings-field full">
              <span>签名密钥</span>
              <input
                v-model="memosForm.secret"
                type="text"
                :placeholder="memosForm.secret_masked || '可选，用于外部签名校验'"
              />
            </label>
            <label class="settings-field full readonly-field">
              <span>Webhook 地址</span>
              <input :value="memosForm.webhook_url || '保存后生成'" type="text" readonly />
            </label>
            <label class="settings-field full readonly-field">
              <span>Endpoint Token</span>
              <input :value="memosForm.endpoint_token_masked || '保存后生成'" type="text" readonly />
            </label>
            <label class="settings-field full readonly-field">
              <span>最近错误</span>
              <input :value="memosForm.last_error || '无'" type="text" readonly />
            </label>
          </div>
        </section>
      </article>

      <article v-else-if="activeSection === 'notify'" class="settings-panel active-panel">
        <div class="notify-provider-stack">
          <section class="notify-provider-card">
            <div class="settings-panel-head notify-provider-head">
              <div>
                <p class="settings-panel-label">Bark</p>
                <h2>Bark 推送</h2>
              </div>
              <button type="button" class="primary-button compact" :disabled="saving" @click="saveBarkConfig">保存 Bark</button>
            </div>
            <div class="settings-feature-grid single-column">
              <label class="settings-toggle-card full">
                <div>
                  <strong>启用 Bark</strong>
                  <p>任务提醒会通过 Bark 推送到你的设备。</p>
                </div>
                <input v-model="barkForm.enabled" type="checkbox" />
              </label>
              <label class="settings-field full">
              <span>服务地址</span>
              <input v-model="barkForm.base_url" type="url" placeholder="https://api.day.app" />
            </label>
            <label class="settings-field full">
              <span>设备密钥</span>
              <input v-model="barkForm.device_key" type="text" :placeholder="barkForm.device_key_masked || '请输入 Bark 设备密钥'" />
            </label>
              <label class="settings-field full">
                <span>用户名</span>
                <input v-model="barkForm.username" type="text" placeholder="可选，反向代理开启鉴权时填写" />
              </label>
              <label class="settings-field full">
                <span>密码</span>
                <input
                  v-model="barkForm.password"
                  type="password"
                  :placeholder="barkForm.has_password ? '已保存旧密码，留空则保留' : '可选，反向代理开启鉴权时填写'"
                />
              </label>
            </div>
          </section>

          <section class="notify-provider-card">
            <div class="settings-panel-head notify-provider-head">
              <div>
                <p class="settings-panel-label">邮箱</p>
                <h2>邮箱通知</h2>
              </div>
              <button type="button" class="primary-button compact" :disabled="saving" @click="saveEmailConfig">保存邮箱</button>
            </div>
            <div class="settings-feature-grid">
              <label class="settings-toggle-card full">
                <div>
                  <strong>启用邮箱通知</strong>
                  <p>通过 SMTP 向一个或多个邮箱发送任务提醒。</p>
                </div>
                <input v-model="emailForm.enabled" type="checkbox" />
              </label>
              <label class="settings-field">
                <span>SMTP 服务器</span>
                <input v-model="emailForm.host" type="text" placeholder="smtp.example.com" />
              </label>
              <label class="settings-field narrow">
                <span>端口</span>
                <input v-model="emailForm.port" type="number" min="1" step="1" />
              </label>
              <label class="settings-field">
                <span>登录账号</span>
                <input v-model="emailForm.username" type="text" placeholder="bot@example.com" />
              </label>
              <label class="settings-field">
                <span>发件人</span>
                <input v-model="emailForm.sender" type="email" placeholder="bot@example.com" />
              </label>
              <label class="settings-field full">
                <span>密码</span>
                <input
                  v-model="emailForm.password"
                  type="password"
                  :placeholder="emailForm.has_password ? '已保存旧密码，留空则保留' : '请输入 SMTP 密码或授权码'"
                />
              </label>
              <label class="settings-field full">
                <span>收件人</span>
                <input v-model="emailForm.recipients_text" type="text" placeholder="多个邮箱用逗号分隔" />
              </label>
              <label class="settings-toggle-card full">
                <div>
                  <strong>启用 TLS</strong>
                  <p>大多数 SMTP 服务商都建议开启。</p>
                </div>
                <input v-model="emailForm.use_tls" type="checkbox" />
              </label>
            </div>
          </section>

          <section class="notify-provider-card">
            <div class="settings-panel-head notify-provider-head">
              <div>
                <p class="settings-panel-label">Gotify</p>
                <h2>Gotify 推送</h2>
              </div>
              <button type="button" class="primary-button compact" :disabled="saving" @click="saveGotifyConfig">保存 Gotify</button>
            </div>
            <div class="settings-feature-grid">
              <label class="settings-toggle-card full">
                <div>
                  <strong>启用 Gotify</strong>
                  <p>任务提醒会通过自建 Gotify 消息中心发送。</p>
                </div>
                <input v-model="gotifyForm.enabled" type="checkbox" />
              </label>
              <label class="settings-field full">
                <span>服务地址</span>
                <input v-model="gotifyForm.base_url" type="url" placeholder="https://gotify.example.com" />
              </label>
              <label class="settings-field full">
                <span>应用令牌</span>
                <input
                  v-model="gotifyForm.token"
                  type="text"
                  :placeholder="gotifyForm.token_masked || '请输入 Gotify 应用令牌'"
                />
              </label>
              <label class="settings-field narrow">
                <span>默认优先级</span>
                <input v-model="gotifyForm.priority" type="number" min="1" max="10" step="1" />
              </label>
            </div>
          </section>
        </div>
      </article>

      <article v-else-if="activeSection === 'account'" class="settings-panel active-panel">
        <div class="settings-form-grid">
          <label class="settings-field">
            <span>用户名</span>
            <input v-model="accountForm.username" type="text" disabled />
          </label>
          <label class="settings-field">
            <span>邮箱</span>
            <input v-model="accountForm.email" type="email" disabled />
          </label>
          <label class="settings-field">
            <span>时区</span>
            <input v-model="accountForm.timezone" type="text" />
          </label>
        </div>

        <div class="settings-panel-head settings-subsection-head">
          <div>
            <p class="settings-panel-label">安全</p>
            <h2>修改密码</h2>
          </div>
          <button type="button" class="primary-button compact" :disabled="saving" @click="changePassword">更新密码</button>
        </div>

        <div class="settings-feature-grid single-column">
          <label class="settings-field full">
            <span>当前密码</span>
            <input v-model="passwordForm.current_password" type="password" placeholder="请输入当前登录密码" />
          </label>
          <label class="settings-field full">
            <span>新密码</span>
            <input v-model="passwordForm.new_password" type="password" placeholder="至少 8 位" />
          </label>
          <label class="settings-field full">
            <span>确认新密码</span>
            <input v-model="passwordForm.confirm_password" type="password" placeholder="再次输入新密码" />
          </label>
        </div>
      </article>

      <article v-else class="settings-panel active-panel">
        <div class="settings-panel-head">
          <div>
            <p class="settings-panel-label">模型能力</p>
            <h2>LLM 设置</h2>
          </div>
          <button type="button" class="primary-button compact" :disabled="saving" @click="saveLlmConfig">保存 LLM</button>
        </div>

        <div class="settings-feature-grid single-column">
          <label class="settings-toggle-card full">
            <div>
              <strong>启用 LLM</strong>
              <p>允许系统调用大模型生成摘要、建议和计划能力。</p>
            </div>
            <input v-model="llmForm.enabled" type="checkbox" />
          </label>
          <label class="settings-field">
            <span>服务提供方</span>
            <select v-model="llmForm.provider">
              <option value="openai_compatible">openai_compatible</option>
            </select>
          </label>
          <label class="settings-field">
            <span>模型</span>
            <input v-model="llmForm.model_name" type="text" />
          </label>
          <label class="settings-field full">
            <span>接口地址</span>
            <input v-model="llmForm.api_base" type="url" />
          </label>
          <label class="settings-field full">
            <span>接口密钥</span>
            <input
              v-model="llmForm.api_key"
              type="password"
              :placeholder="llmForm.has_api_key ? '已保存旧 Key，留空则保留' : '请输入 API Key'"
            />
          </label>
          <label class="settings-field full">
            <span>摘要 Prompt</span>
            <textarea v-model="llmForm.summary_prompt" rows="4" placeholder="可选，自定义总结风格提示词"></textarea>
          </label>
        </div>
      </article>
    </section>
  </main>
</template>
