<script setup>
import { computed, onMounted, reactive, ref, watch } from 'vue'
import AppRail from './AppRail.vue'
import AppMobileTopbar from './AppMobileTopbar.vue'
import BrandLogo from './BrandLogo.vue'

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
  initialSection: {
    type: String,
    default: 'task-sources',
  },
})

const emit = defineEmits(['back', 'open-today', 'open-planning', 'logout', 'configs-updated', 'section-change'])

const sections = [
  { id: 'task-sources', label: '任务源' },
  { id: 'notify', label: '通知组件' },
  { id: 'account', label: '账号设置' },
  { id: 'planning', label: '规划偏好' },
  { id: 'llm', label: 'LLM 设置' },
]

const activeSection = ref(props.initialSection || 'task-sources')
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

const feishuForm = reactive({
  enabled: false,
  app_id: '',
  app_secret: '',
  has_app_secret: false,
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

const ticktickForm = reactive({
  id: null,
  name: '滴答清单',
  enabled: false,
  list_id: '',
  feed_url: '',
  sync_interval_minutes: 5,
  lookback_days: 7,
  default_tags_text: '',
  last_synced_at: '',
  last_error: '',
})

const googleCalendarForm = reactive({
  id: null,
  name: 'Google Calendar',
  enabled: false,
  list_id: '',
  feed_url: '',
  sync_interval_minutes: 5,
  lookback_days: 7,
  default_tags_text: '',
  last_synced_at: '',
  last_error: '',
})

const iCloudCalendarForm = reactive({
  id: null,
  name: 'iCloud Calendar',
  enabled: false,
  list_id: '',
  feed_url: '',
  sync_interval_minutes: 5,
  lookback_days: 7,
  default_tags_text: '',
  last_synced_at: '',
  last_error: '',
})

const microsoftTodoForm = reactive({
  id: null,
  name: 'Microsoft To Do',
  enabled: false,
  list_id: '',
  access_token: '',
  access_token_masked: '',
  todo_list_id: '',
  sync_interval_minutes: 5,
  default_tags_text: '',
  last_synced_at: '',
  last_error: '',
})

const imapEmailForm = reactive({
  id: null,
  name: '邮件收件箱',
  enabled: false,
  list_id: '',
  host: '',
  port: 993,
  username: '',
  password: '',
  password_masked: '',
  mailbox: 'INBOX',
  sync_interval_minutes: 5,
  max_messages_per_sync: 50,
  unread_only: false,
  subject_keywords_text: '',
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

const llmApiBaseByProvider = {
  openai_compatible: 'https://api.openai.com/v1',
  deepseek: 'https://api.deepseek.com/v1',
}

const planningForm = reactive({
  learning_enabled: false,
  planning_horizon_days: 3,
  week_start_day: 'monday',
  daily_ritual_prompt_start: '08:00',
  daily_ritual_prompt_end: '12:00',
  evening_ritual_prompt_start: '19:00',
  evening_ritual_prompt_end: '22:00',
  weekday_work_morning_start: '09:00',
  weekday_work_morning_end: '12:00',
  weekday_work_afternoon_start: '14:00',
  weekday_work_afternoon_end: '18:00',
  weekday_study_start: '19:00',
  weekday_study_end: '21:00',
  weekend_leisure_start: '14:00',
  weekend_leisure_end: '22:00',
  holiday_leisure_start: '10:00',
  holiday_leisure_end: '22:00',
  planning_notes: '',
  last_learning_summary: '',
  last_learned_at: '',
})

const mcpScopeOptions = [
  { value: 'tasks.read', label: 'tasks.read' },
  { value: 'tasks.write', label: 'tasks.write' },
  { value: 'tasks.manage', label: 'tasks.manage' },
  { value: 'tasks.delete', label: 'tasks.delete' },
]

const mcpTokenForm = reactive({
  name: '',
  scopes: mcpScopeOptions.map((item) => item.value),
})

const mcpTokens = ref([])
const createdMcpTokenPlaintext = ref('')

const sourceMeta = {
  todoist: {
    provider: 'todoist',
    title: 'Todoist',
    caption: '双向同步',
    tone: 'todo',
    description: '支持手动拉取 Todoist 任务，并把 TimeAssistant 中的创建、更新、完成、重开同步回 Todoist。',
  },
  ticktick: {
    provider: 'ticktick',
    title: '滴答清单',
    caption: 'ICS 单向同步',
    tone: 'todo',
    description: '通过滴答清单公开订阅地址定时拉取任务，单向导入到 TimeAssistant。',
  },
  google_calendar: {
    provider: 'google_calendar',
    title: 'Google Calendar',
    caption: 'ICS 单向同步',
    tone: 'todo',
    description: '通过 Google Calendar 的 ICS 订阅地址定时拉取日程，单向导入到 TimeAssistant。',
  },
  icloud_calendar: {
    provider: 'icloud_calendar',
    title: 'iCloud Calendar',
    caption: 'ICS 单向同步',
    tone: 'todo',
    description: '通过 iCloud Calendar 的公开订阅地址定时拉取日程，单向导入到 TimeAssistant。',
  },
  microsoft_todo: {
    provider: 'microsoft_todo',
    title: 'Microsoft To Do',
    caption: '双向同步',
    tone: 'todo',
    description: '通过 Microsoft Graph 与 Microsoft To Do 任务清单双向同步任务状态、时间和提醒。',
  },
  imap_email: {
    provider: 'imap_email',
    title: '邮件收件箱',
    caption: 'IMAP 单向同步',
    tone: 'todo',
    description: '通过 IMAP 只读拉取收件箱邮件，并把邮件转换成任务。不会删除邮件，也不会影响其他客户端查看。',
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
      description: '统一管理任务来源、同步模式和同步状态。当前已接入 Todoist、Microsoft To Do、滴答清单、Google Calendar、iCloud Calendar 和 Memos，共用同一套来源管理视图。',
      bullets: [
        'Todoist 支持手动同步与双向状态回写。',
        'Microsoft To Do 支持通过 Graph API 双向同步。',
        '滴答清单通过公开订阅地址单向导入任务。',
        'Google Calendar 通过 ICS 订阅地址单向导入日程。',
        'iCloud Calendar 通过日历订阅地址单向导入日程。',
        '邮件收件箱通过 IMAP 只读导入邮件，不改已读状态也不删除原邮件。',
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
  if (activeSection.value === 'planning') {
    return {
      title: '规划偏好',
      description: '定义工作、学习、娱乐核心时间，并可设置一周从周一还是周日开始。这些信息会进入 LLM 规划上下文。',
      bullets: [
        '工作、学习、周末娱乐、节假日娱乐时段会作为规划硬偏好传给模型。',
        '周视图、周报窗口和定时周报会按你的每周起始日对齐。',
        '可补充额外规划说明，例如午休、接娃、健身等限制。',
        '开启学习后，系统会基于历史任务时间分布总结你的习惯。',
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
  return [barkForm.enabled, emailForm.enabled, gotifyForm.enabled, feishuForm.enabled].filter(Boolean).length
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
  if (feishuForm.app_id || feishuForm.has_app_secret) {
    count += 1
  }
  return count
})
const selectedSectionLabel = computed(() => sections.find((item) => item.id === activeSection.value)?.label || '设置')
const taskSourceCards = computed(() => {
  return ['todoist', 'microsoft_todo', 'ticktick', 'google_calendar', 'icloud_calendar', 'imap_email', 'memos'].map((provider) => {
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
  { label: 'MCP Token', value: String(mcpTokens.value.length) },
]))
const llmOverview = computed(() => ([
  { label: '状态', value: llmForm.enabled ? '已启用' : '未启用' },
  { label: '提供方', value: llmForm.provider || '未设置' },
  { label: '模型', value: llmForm.model_name || '未设置' },
]))
const planningOverview = computed(() => ([
  { label: '学习', value: planningForm.learning_enabled ? '已开启' : '未开启' },
  { label: '规划周期', value: `${planningForm.planning_horizon_days || 3} 天` },
  { label: '每周开始', value: planningForm.week_start_day === 'sunday' ? '周日' : '周一' },
  { label: '今日计划弹窗', value: `${planningForm.daily_ritual_prompt_start} - ${planningForm.daily_ritual_prompt_end}` },
  { label: '晚间收尾弹窗', value: `${planningForm.evening_ritual_prompt_start} - ${planningForm.evening_ritual_prompt_end}` },
  { label: '上午工作', value: `${planningForm.weekday_work_morning_start} - ${planningForm.weekday_work_morning_end}` },
  { label: '下午工作', value: `${planningForm.weekday_work_afternoon_start} - ${planningForm.weekday_work_afternoon_end}` },
  { label: '学习核心时段', value: `${planningForm.weekday_study_start} - ${planningForm.weekday_study_end}` },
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
  if (activeSection.value === 'planning') {
    return planningOverview.value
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

  const ticktick = taskSources.value.find((item) => item.provider === 'ticktick') || null
  ticktickForm.id = ticktick?.id || null
  ticktickForm.name = ticktick?.name || '滴答清单'
  ticktickForm.enabled = Boolean(ticktick?.enabled)
  ticktickForm.list_id = ticktick?.list_id ? String(ticktick.list_id) : (props.lists[0] ? String(props.lists[0].id) : '')
  ticktickForm.feed_url = ticktick?.sync_config?.feed_url || ''
  ticktickForm.sync_interval_minutes = Number(ticktick?.sync_config?.sync_interval_minutes || 5)
  ticktickForm.lookback_days = Number(ticktick?.sync_config?.lookback_days ?? 7)
  ticktickForm.default_tags_text = normalizeTagsText(ticktick?.sync_config?.default_tags)
  ticktickForm.last_synced_at = ticktick?.last_synced_at || ''
  ticktickForm.last_error = ticktick?.last_error || ''

  const googleCalendar = taskSources.value.find((item) => item.provider === 'google_calendar') || null
  googleCalendarForm.id = googleCalendar?.id || null
  googleCalendarForm.name = googleCalendar?.name || 'Google Calendar'
  googleCalendarForm.enabled = Boolean(googleCalendar?.enabled)
  googleCalendarForm.list_id = googleCalendar?.list_id ? String(googleCalendar.list_id) : (props.lists[0] ? String(props.lists[0].id) : '')
  googleCalendarForm.feed_url = googleCalendar?.sync_config?.feed_url || ''
  googleCalendarForm.sync_interval_minutes = Number(googleCalendar?.sync_config?.sync_interval_minutes || 5)
  googleCalendarForm.lookback_days = Number(googleCalendar?.sync_config?.lookback_days ?? 7)
  googleCalendarForm.default_tags_text = normalizeTagsText(googleCalendar?.sync_config?.default_tags)
  googleCalendarForm.last_synced_at = googleCalendar?.last_synced_at || ''
  googleCalendarForm.last_error = googleCalendar?.last_error || ''

  const iCloudCalendar = taskSources.value.find((item) => item.provider === 'icloud_calendar') || null
  iCloudCalendarForm.id = iCloudCalendar?.id || null
  iCloudCalendarForm.name = iCloudCalendar?.name || 'iCloud Calendar'
  iCloudCalendarForm.enabled = Boolean(iCloudCalendar?.enabled)
  iCloudCalendarForm.list_id = iCloudCalendar?.list_id ? String(iCloudCalendar.list_id) : (props.lists[0] ? String(props.lists[0].id) : '')
  iCloudCalendarForm.feed_url = iCloudCalendar?.sync_config?.feed_url || ''
  iCloudCalendarForm.sync_interval_minutes = Number(iCloudCalendar?.sync_config?.sync_interval_minutes || 5)
  iCloudCalendarForm.lookback_days = Number(iCloudCalendar?.sync_config?.lookback_days ?? 7)
  iCloudCalendarForm.default_tags_text = normalizeTagsText(iCloudCalendar?.sync_config?.default_tags)
  iCloudCalendarForm.last_synced_at = iCloudCalendar?.last_synced_at || ''
  iCloudCalendarForm.last_error = iCloudCalendar?.last_error || ''

  const microsoftTodo = taskSources.value.find((item) => item.provider === 'microsoft_todo') || null
  microsoftTodoForm.id = microsoftTodo?.id || null
  microsoftTodoForm.name = microsoftTodo?.name || 'Microsoft To Do'
  microsoftTodoForm.enabled = Boolean(microsoftTodo?.enabled)
  microsoftTodoForm.list_id = microsoftTodo?.list_id ? String(microsoftTodo.list_id) : (props.lists[0] ? String(props.lists[0].id) : '')
  microsoftTodoForm.access_token = ''
  microsoftTodoForm.access_token_masked = microsoftTodo?.auth_config?.access_token || microsoftTodo?.config?.access_token || ''
  microsoftTodoForm.todo_list_id = microsoftTodo?.sync_config?.todo_list_id ? String(microsoftTodo.sync_config.todo_list_id) : ''
  microsoftTodoForm.sync_interval_minutes = Number(microsoftTodo?.sync_config?.sync_interval_minutes || 5)
  microsoftTodoForm.default_tags_text = normalizeTagsText(microsoftTodo?.sync_config?.default_tags)
  microsoftTodoForm.last_synced_at = microsoftTodo?.last_synced_at || ''
  microsoftTodoForm.last_error = microsoftTodo?.last_error || ''

  const imapEmail = taskSources.value.find((item) => item.provider === 'imap_email') || null
  imapEmailForm.id = imapEmail?.id || null
  imapEmailForm.name = imapEmail?.name || '邮件收件箱'
  imapEmailForm.enabled = Boolean(imapEmail?.enabled)
  imapEmailForm.list_id = imapEmail?.list_id ? String(imapEmail.list_id) : (props.lists[0] ? String(props.lists[0].id) : '')
  imapEmailForm.host = imapEmail?.auth_config?.host || imapEmail?.config?.host || ''
  imapEmailForm.port = Number(imapEmail?.auth_config?.port || imapEmail?.config?.port || 993)
  imapEmailForm.username = imapEmail?.auth_config?.username || imapEmail?.config?.username || ''
  imapEmailForm.password = ''
  imapEmailForm.password_masked = imapEmail?.auth_config?.password || imapEmail?.config?.password || ''
  imapEmailForm.mailbox = imapEmail?.sync_config?.mailbox || 'INBOX'
  imapEmailForm.sync_interval_minutes = Number(imapEmail?.sync_config?.sync_interval_minutes || 5)
  imapEmailForm.max_messages_per_sync = Number(imapEmail?.sync_config?.max_messages_per_sync || 50)
  imapEmailForm.unread_only = Boolean(imapEmail?.sync_config?.unread_only)
  imapEmailForm.subject_keywords_text = normalizeTagsText(imapEmail?.sync_config?.subject_keywords)
  imapEmailForm.default_tags_text = normalizeTagsText(imapEmail?.sync_config?.default_tags)
  imapEmailForm.last_synced_at = imapEmail?.last_synced_at || ''
  imapEmailForm.last_error = imapEmail?.last_error || ''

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

async function loadFeishuConfig() {
  try {
    const data = await request('/api/notify-configs/feishu')
    feishuForm.enabled = data.enabled
    feishuForm.app_id = data.config.app_id || data.config.client_id || ''
    feishuForm.app_secret = ''
    feishuForm.has_app_secret = Boolean(data.config.app_secret || data.config.client_secret)
  } catch (err) {
    if (String(err.message).includes('not found')) {
      feishuForm.enabled = false
      feishuForm.app_id = ''
      feishuForm.app_secret = ''
      feishuForm.has_app_secret = false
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
    llmForm.api_base = data.api_base || llmApiBaseByProvider[llmForm.provider] || 'https://api.openai.com/v1'
    llmForm.api_key = ''
    llmForm.has_api_key = Boolean(data.has_api_key)
    llmForm.summary_prompt = data.config.summary_prompt || ''
  } catch (err) {
    if (String(err.message).includes('not found')) {
      llmForm.enabled = false
      llmForm.provider = 'openai_compatible'
      llmForm.model_name = 'gpt-4.1-mini'
      llmForm.api_base = llmApiBaseByProvider.openai_compatible
      llmForm.api_key = ''
      llmForm.has_api_key = false
      llmForm.summary_prompt = ''
      return
    }
    throw err
  }
}

async function loadUserPreferences() {
  const data = await request('/api/user-preferences')
  planningForm.learning_enabled = Boolean(data.learning_enabled)
  planningForm.planning_horizon_days = Number(data.preference.planning_horizon_days || 3)
  planningForm.week_start_day = data.preference.week_start_day === 'sunday' ? 'sunday' : 'monday'
  planningForm.daily_ritual_prompt_start = data.preference.daily_ritual_prompt_start || '08:00'
  planningForm.daily_ritual_prompt_end = data.preference.daily_ritual_prompt_end || '12:00'
  planningForm.evening_ritual_prompt_start = data.preference.evening_ritual_prompt_start || '19:00'
  planningForm.evening_ritual_prompt_end = data.preference.evening_ritual_prompt_end || '22:00'
  planningForm.weekday_work_morning_start = data.preference.weekday_work_morning_start || data.preference.weekday_work_start || '09:00'
  planningForm.weekday_work_morning_end = data.preference.weekday_work_morning_end || data.preference.weekday_work_end || '12:00'
  planningForm.weekday_work_afternoon_start = data.preference.weekday_work_afternoon_start || '14:00'
  planningForm.weekday_work_afternoon_end = data.preference.weekday_work_afternoon_end || '18:00'
  planningForm.weekday_study_start = data.preference.weekday_study_start || '19:00'
  planningForm.weekday_study_end = data.preference.weekday_study_end || '21:00'
  planningForm.weekend_leisure_start = data.preference.weekend_leisure_start || '14:00'
  planningForm.weekend_leisure_end = data.preference.weekend_leisure_end || '22:00'
  planningForm.holiday_leisure_start = data.preference.holiday_leisure_start || '10:00'
  planningForm.holiday_leisure_end = data.preference.holiday_leisure_end || '22:00'
  planningForm.planning_notes = data.preference.planning_notes || ''
  planningForm.last_learning_summary = data.last_learning_summary || ''
  planningForm.last_learned_at = data.last_learned_at || ''
}

async function loadMcpTokens() {
  const data = await request('/api/mcp/tokens')
  mcpTokens.value = Array.isArray(data.items) ? data.items : []
}

async function createMcpToken() {
  const name = mcpTokenForm.name.trim()
  if (!name) {
    setError('请输入 Token 名称')
    return
  }
  if (!mcpTokenForm.scopes.length) {
    setError('至少选择一个 scope')
    return
  }

  saving.value = true
  try {
    const data = await request('/api/mcp/tokens', {
      method: 'POST',
      body: JSON.stringify({
        name,
        scopes: mcpTokenForm.scopes,
        never_expires: true,
      }),
    })
    createdMcpTokenPlaintext.value = data.token || ''
    mcpTokenForm.name = ''
    mcpTokenForm.scopes = mcpScopeOptions.map((item) => item.value)
    await loadMcpTokens()
    setMessage('MCP Token 创建成功，请立即复制保存')
  } catch (err) {
    setError(err.message)
  } finally {
    saving.value = false
  }
}

async function revokeMcpToken(tokenId) {
  if (!window.confirm('确认要吊销这个 Token 吗？吊销后不可恢复。')) {
    return
  }

  saving.value = true
  try {
    await request(`/api/mcp/tokens/${tokenId}/revoke`, { method: 'POST' })
    await loadMcpTokens()
    setMessage('Token 已吊销')
  } catch (err) {
    setError(err.message)
  } finally {
    saving.value = false
  }
}

async function copyCreatedMcpToken() {
  if (!createdMcpTokenPlaintext.value) {
    return
  }
  try {
    await navigator.clipboard.writeText(createdMcpTokenPlaintext.value)
    setMessage('Token 已复制到剪贴板')
  } catch (err) {
    setError('复制失败，请手动复制')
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
      loadFeishuConfig(),
      loadLlmConfig(),
      loadUserPreferences(),
      loadMcpTokens(),
    ])
  } catch (err) {
    setError(err.message)
  } finally {
    loading.value = false
  }
}

async function saveTaskSource(provider) {
  const formByProvider = {
    todoist: todoistForm,
    microsoft_todo: microsoftTodoForm,
    ticktick: ticktickForm,
    google_calendar: googleCalendarForm,
    icloud_calendar: iCloudCalendarForm,
    imap_email: imapEmailForm,
    memos: memosForm,
  }
  const form = formByProvider[provider]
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

  if (provider === 'todoist') {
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
  } else if (provider === 'microsoft_todo') {
    const tags = microsoftTodoForm.default_tags_text
      .split(',')
      .map((item) => item.trim())
      .filter(Boolean)
    payload.sync_config = {
      todo_list_id: microsoftTodoForm.todo_list_id.trim(),
      sync_interval_minutes: Number(microsoftTodoForm.sync_interval_minutes || 5),
      default_tags: tags,
    }
    if (microsoftTodoForm.access_token) {
      payload.auth_config = { access_token: microsoftTodoForm.access_token }
    }
  } else if (provider === 'ticktick') {
    const tags = ticktickForm.default_tags_text
      .split(',')
      .map((item) => item.trim())
      .filter(Boolean)
    payload.sync_config = {
      feed_url: ticktickForm.feed_url.trim(),
      sync_interval_minutes: Number(ticktickForm.sync_interval_minutes || 5),
      lookback_days: Number(ticktickForm.lookback_days ?? 7),
      default_tags: tags,
    }
  } else if (provider === 'google_calendar') {
    const tags = googleCalendarForm.default_tags_text
      .split(',')
      .map((item) => item.trim())
      .filter(Boolean)
    payload.sync_config = {
      feed_url: googleCalendarForm.feed_url.trim(),
      sync_interval_minutes: Number(googleCalendarForm.sync_interval_minutes || 5),
      lookback_days: Number(googleCalendarForm.lookback_days ?? 7),
      default_tags: tags,
    }
  } else if (provider === 'icloud_calendar') {
    const tags = iCloudCalendarForm.default_tags_text
      .split(',')
      .map((item) => item.trim())
      .filter(Boolean)
    payload.sync_config = {
      feed_url: iCloudCalendarForm.feed_url.trim(),
      sync_interval_minutes: Number(iCloudCalendarForm.sync_interval_minutes || 5),
      lookback_days: Number(iCloudCalendarForm.lookback_days ?? 7),
      default_tags: tags,
    }
  } else if (provider === 'imap_email') {
    const tags = imapEmailForm.default_tags_text
      .split(',')
      .map((item) => item.trim())
      .filter(Boolean)
    const keywords = imapEmailForm.subject_keywords_text
      .split(',')
      .map((item) => item.trim())
      .filter(Boolean)
    payload.sync_config = {
      mailbox: imapEmailForm.mailbox.trim() || 'INBOX',
      sync_interval_minutes: Number(imapEmailForm.sync_interval_minutes || 5),
      max_messages_per_sync: Number(imapEmailForm.max_messages_per_sync || 50),
      unread_only: Boolean(imapEmailForm.unread_only),
      subject_keywords: keywords,
      default_tags: tags,
    }
    payload.auth_config = {
      host: imapEmailForm.host.trim(),
      port: Number(imapEmailForm.port || 993),
      username: imapEmailForm.username.trim(),
    }
    if (imapEmailForm.password) {
      payload.auth_config.password = imapEmailForm.password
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
  const formByProvider = {
    todoist: todoistForm,
    microsoft_todo: microsoftTodoForm,
    ticktick: ticktickForm,
    google_calendar: googleCalendarForm,
    icloud_calendar: iCloudCalendarForm,
    imap_email: imapEmailForm,
    memos: memosForm,
  }
  const form = formByProvider[provider]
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

async function saveFeishuConfig() {
  saving.value = true
  try {
    await request('/api/notify-configs/feishu', {
      method: 'PUT',
      body: JSON.stringify({
        enabled: feishuForm.enabled,
        config: {
          app_id: feishuForm.app_id,
          app_secret: feishuForm.app_secret,
        },
      }),
    })
    await loadFeishuConfig()
    emit('configs-updated')
    setMessage('飞书机器人配置已保存')
  } catch (err) {
    setError(err.message)
  } finally {
    saving.value = false
  }
}

async function testFeishuConfig() {
  saving.value = true
  try {
    await request('/api/notify-configs/feishu/test', {
      method: 'POST',
      body: JSON.stringify({
        title: 'TimeAssistant 飞书测试通知',
        message: '这是一条测试消息，用于验证飞书机器人配置是否生效。',
      }),
    })
    setMessage('飞书测试通知已发送，请到目标会话检查')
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


async function saveUserPreferences() {
  saving.value = true
  try {
    await request('/api/user-preferences', {
      method: 'PUT',
      body: JSON.stringify({
        learning_enabled: planningForm.learning_enabled,
        preference: {
          planning_horizon_days: Number(planningForm.planning_horizon_days || 3),
          week_start_day: planningForm.week_start_day,
          daily_ritual_prompt_start: planningForm.daily_ritual_prompt_start,
          daily_ritual_prompt_end: planningForm.daily_ritual_prompt_end,
          evening_ritual_prompt_start: planningForm.evening_ritual_prompt_start,
          evening_ritual_prompt_end: planningForm.evening_ritual_prompt_end,
          weekday_work_morning_start: planningForm.weekday_work_morning_start,
          weekday_work_morning_end: planningForm.weekday_work_morning_end,
          weekday_work_afternoon_start: planningForm.weekday_work_afternoon_start,
          weekday_work_afternoon_end: planningForm.weekday_work_afternoon_end,
          weekday_study_start: planningForm.weekday_study_start,
          weekday_study_end: planningForm.weekday_study_end,
          weekend_leisure_start: planningForm.weekend_leisure_start,
          weekend_leisure_end: planningForm.weekend_leisure_end,
          holiday_leisure_start: planningForm.holiday_leisure_start,
          holiday_leisure_end: planningForm.holiday_leisure_end,
          planning_notes: planningForm.planning_notes,
        },
      }),
    })
    await loadUserPreferences()
    setMessage('规划偏好已保存')
  } catch (err) {
    setError(err.message)
  } finally {
    saving.value = false
  }
}

onMounted(() => {
  hydrateSettings()
})

watch(
  () => props.initialSection,
  (value) => {
    activeSection.value = value || 'task-sources'
  },
)

watch(activeSection, (value) => {
  emit('section-change', value || 'task-sources')
})

watch(
  () => llmForm.provider,
  (nextProvider, prevProvider) => {
    if (nextProvider === prevProvider) {
      return
    }
    if (!llmForm.api_base || llmForm.api_base === llmApiBaseByProvider[prevProvider]) {
      llmForm.api_base = llmApiBaseByProvider[nextProvider] || llmForm.api_base
    }
    if (nextProvider === 'deepseek' && (!llmForm.model_name || llmForm.model_name === 'gpt-4.1-mini')) {
      llmForm.model_name = 'deepseek-chat'
    }
  },
)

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

function getNextSyncTime(form) {
  if (!form.enabled || !form.id) {
    return '未启用自动同步'
  }
  const interval = Math.max(1, Number(form.sync_interval_minutes || 5))
  const lastSyncedAt = parseDateTimeText(form.last_synced_at)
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
      @open-today="emit('open-today')"
      @open-planning="emit('open-planning')"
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
      @open-today="emit('open-today')"
      @open-planning="emit('open-planning')"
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

      <div v-if="sectionOverview.length" class="settings-overview-pills">
        <span v-for="item in sectionOverview" :key="item.label" class="settings-overview-pill">
          <strong>{{ item.value }}</strong>
          <span>{{ item.label }}</span>
        </span>
      </div>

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
              <input :value="getNextSyncTime(todoistForm)" type="text" readonly />
            </label>
            <label class="settings-field full readonly-field">
              <span>最近错误</span>
              <input :value="todoistForm.last_error || '无'" type="text" readonly />
            </label>
          </div>
        </section>

        <section v-else-if="activeSourceProvider === 'microsoft_todo'" class="settings-panel source-editor-panel">
          <div class="settings-panel-head">
            <div>
              <p class="settings-panel-label">Microsoft To Do</p>
              <h2>Microsoft To Do 双向任务源</h2>
            </div>
            <div class="settings-inline-row">
              <button
                type="button"
                class="ghost-button compact"
                :disabled="syncingSourceId === microsoftTodoForm.id || !microsoftTodoForm.id"
                @click="syncTaskSource('microsoft_todo')"
              >
                {{ syncingSourceId === microsoftTodoForm.id ? '同步中...' : '立即同步' }}
              </button>
              <button type="button" class="primary-button compact" :disabled="saving" @click="saveTaskSource('microsoft_todo')">保存任务源</button>
            </div>
          </div>

          <div class="settings-feature-grid">
            <label class="settings-toggle-card full">
              <div>
                <strong>启用 Microsoft To Do</strong>
                <p>保存后会从 Microsoft Graph 拉取任务，并把本地创建、更新、完成、重开回写到 Microsoft To Do。</p>
              </div>
              <input v-model="microsoftTodoForm.enabled" type="checkbox" />
            </label>
            <label class="settings-field">
              <span>显示名称</span>
              <input v-model="microsoftTodoForm.name" type="text" placeholder="例如：Work Microsoft To Do" />
            </label>
            <label class="settings-field">
              <span>接收清单</span>
              <select v-model="microsoftTodoForm.list_id">
                <option value="">请选择清单</option>
                <option v-for="list in lists" :key="list.id" :value="String(list.id)">{{ list.name }}</option>
              </select>
            </label>
            <label class="settings-field full">
              <span>Access Token</span>
              <input
                v-model="microsoftTodoForm.access_token"
                type="password"
                :placeholder="microsoftTodoForm.access_token_masked || '输入 Microsoft Graph Access Token'"
              />
            </label>
            <label class="settings-field full">
              <span>远程任务清单 ID</span>
              <input v-model="microsoftTodoForm.todo_list_id" type="text" placeholder="输入 Microsoft To Do 的 todo list id" />
            </label>
            <label class="settings-field">
              <span>自动同步间隔</span>
              <input v-model="microsoftTodoForm.sync_interval_minutes" type="number" min="1" step="1" placeholder="默认 5 分钟" />
            </label>
            <label class="settings-field">
              <span>默认标签</span>
              <input v-model="microsoftTodoForm.default_tags_text" type="text" placeholder="多个标签用逗号分隔" />
            </label>
            <label class="settings-field full readonly-field">
              <span>最近同步时间</span>
              <input :value="microsoftTodoForm.last_synced_at || '尚未同步'" type="text" readonly />
            </label>
            <label class="settings-field full readonly-field">
              <span>下次预计同步时间</span>
              <input :value="getNextSyncTime(microsoftTodoForm)" type="text" readonly />
            </label>
            <label class="settings-field full readonly-field">
              <span>最近错误</span>
              <input :value="microsoftTodoForm.last_error || '无'" type="text" readonly />
            </label>
          </div>
        </section>

        <section v-else-if="activeSourceProvider === 'ticktick'" class="settings-panel source-editor-panel">
          <div class="settings-panel-head">
            <div>
              <p class="settings-panel-label">滴答清单</p>
              <h2>滴答清单订阅任务源</h2>
            </div>
            <div class="settings-inline-row">
              <button
                type="button"
                class="ghost-button compact"
                :disabled="syncingSourceId === ticktickForm.id || !ticktickForm.id"
                @click="syncTaskSource('ticktick')"
              >
                {{ syncingSourceId === ticktickForm.id ? '同步中...' : '立即同步' }}
              </button>
              <button type="button" class="primary-button compact" :disabled="saving" @click="saveTaskSource('ticktick')">保存任务源</button>
            </div>
          </div>

          <div class="settings-feature-grid">
            <label class="settings-toggle-card full">
              <div>
                <strong>启用滴答清单订阅</strong>
                <p>通过滴答清单公开日历订阅地址，按固定间隔单向导入任务。</p>
              </div>
              <input v-model="ticktickForm.enabled" type="checkbox" />
            </label>
            <label class="settings-field">
              <span>显示名称</span>
              <input v-model="ticktickForm.name" type="text" placeholder="例如：个人滴答清单" />
            </label>
            <label class="settings-field">
              <span>接收清单</span>
              <select v-model="ticktickForm.list_id">
                <option value="">请选择清单</option>
                <option v-for="list in lists" :key="list.id" :value="String(list.id)">{{ list.name }}</option>
              </select>
            </label>
            <label class="settings-field full">
              <span>订阅地址</span>
              <input
                v-model="ticktickForm.feed_url"
                type="url"
                placeholder="https://dida365.com/pub/calendar/feeds/.../basic.ics"
              />
            </label>
            <label class="settings-field">
              <span>自动同步间隔</span>
              <input v-model="ticktickForm.sync_interval_minutes" type="number" min="1" step="1" placeholder="默认 5 分钟" />
            </label>
            <label class="settings-field">
              <span>回溯天数</span>
              <input v-model="ticktickForm.lookback_days" type="number" min="0" step="1" placeholder="默认回溯 7 天" />
            </label>
            <label class="settings-field">
              <span>默认标签</span>
              <input v-model="ticktickForm.default_tags_text" type="text" placeholder="多个标签用逗号分隔" />
            </label>
            <label class="settings-field full readonly-field">
              <span>最近同步时间</span>
              <input :value="ticktickForm.last_synced_at || '尚未同步'" type="text" readonly />
            </label>
            <label class="settings-field full readonly-field">
              <span>下次预计同步时间</span>
              <input :value="getNextSyncTime(ticktickForm)" type="text" readonly />
            </label>
            <label class="settings-field full readonly-field">
              <span>最近错误</span>
              <input :value="ticktickForm.last_error || '无'" type="text" readonly />
            </label>
          </div>
        </section>

        <section v-else-if="activeSourceProvider === 'google_calendar'" class="settings-panel source-editor-panel">
          <div class="settings-panel-head">
            <div>
              <p class="settings-panel-label">Google Calendar</p>
              <h2>Google Calendar 订阅任务源</h2>
            </div>
            <div class="settings-inline-row">
              <button
                type="button"
                class="ghost-button compact"
                :disabled="syncingSourceId === googleCalendarForm.id || !googleCalendarForm.id"
                @click="syncTaskSource('google_calendar')"
              >
                {{ syncingSourceId === googleCalendarForm.id ? '同步中...' : '立即同步' }}
              </button>
              <button type="button" class="primary-button compact" :disabled="saving" @click="saveTaskSource('google_calendar')">保存任务源</button>
            </div>
          </div>

          <div class="settings-feature-grid">
            <label class="settings-toggle-card full">
              <div>
                <strong>启用 Google Calendar 订阅</strong>
                <p>通过 Google Calendar ICS 订阅地址，按固定间隔单向导入日程任务。</p>
              </div>
              <input v-model="googleCalendarForm.enabled" type="checkbox" />
            </label>
            <label class="settings-field">
              <span>显示名称</span>
              <input v-model="googleCalendarForm.name" type="text" placeholder="例如：工作日历" />
            </label>
            <label class="settings-field">
              <span>接收清单</span>
              <select v-model="googleCalendarForm.list_id">
                <option value="">请选择清单</option>
                <option v-for="list in lists" :key="list.id" :value="String(list.id)">{{ list.name }}</option>
              </select>
            </label>
            <label class="settings-field full">
              <span>订阅地址</span>
              <input
                v-model="googleCalendarForm.feed_url"
                type="url"
                placeholder="https://calendar.google.com/calendar/ical/.../basic.ics"
              />
            </label>
            <label class="settings-field">
              <span>自动同步间隔</span>
              <input v-model="googleCalendarForm.sync_interval_minutes" type="number" min="1" step="1" placeholder="默认 5 分钟" />
            </label>
            <label class="settings-field">
              <span>回溯天数</span>
              <input v-model="googleCalendarForm.lookback_days" type="number" min="0" step="1" placeholder="默认回溯 7 天" />
            </label>
            <label class="settings-field">
              <span>默认标签</span>
              <input v-model="googleCalendarForm.default_tags_text" type="text" placeholder="多个标签用逗号分隔" />
            </label>
            <label class="settings-field full readonly-field">
              <span>最近同步时间</span>
              <input :value="googleCalendarForm.last_synced_at || '尚未同步'" type="text" readonly />
            </label>
            <label class="settings-field full readonly-field">
              <span>下次预计同步时间</span>
              <input :value="getNextSyncTime(googleCalendarForm)" type="text" readonly />
            </label>
            <label class="settings-field full readonly-field">
              <span>最近错误</span>
              <input :value="googleCalendarForm.last_error || '无'" type="text" readonly />
            </label>
          </div>
        </section>

        <section v-else-if="activeSourceProvider === 'icloud_calendar'" class="settings-panel source-editor-panel">
          <div class="settings-panel-head">
            <div>
              <p class="settings-panel-label">iCloud Calendar</p>
              <h2>iCloud Calendar 订阅任务源</h2>
            </div>
            <div class="settings-inline-row">
              <button
                type="button"
                class="ghost-button compact"
                :disabled="syncingSourceId === iCloudCalendarForm.id || !iCloudCalendarForm.id"
                @click="syncTaskSource('icloud_calendar')"
              >
                {{ syncingSourceId === iCloudCalendarForm.id ? '同步中...' : '立即同步' }}
              </button>
              <button type="button" class="primary-button compact" :disabled="saving" @click="saveTaskSource('icloud_calendar')">保存任务源</button>
            </div>
          </div>

          <div class="settings-feature-grid">
            <label class="settings-toggle-card full">
              <div>
                <strong>启用 iCloud Calendar 订阅</strong>
                <p>通过 iCloud Calendar 的 ICS 订阅地址，按固定间隔单向导入日程任务。</p>
              </div>
              <input v-model="iCloudCalendarForm.enabled" type="checkbox" />
            </label>
            <label class="settings-field">
              <span>显示名称</span>
              <input v-model="iCloudCalendarForm.name" type="text" placeholder="例如：家庭日历" />
            </label>
            <label class="settings-field">
              <span>接收清单</span>
              <select v-model="iCloudCalendarForm.list_id">
                <option value="">请选择清单</option>
                <option v-for="list in lists" :key="list.id" :value="String(list.id)">{{ list.name }}</option>
              </select>
            </label>
            <label class="settings-field full">
              <span>订阅地址</span>
              <input
                v-model="iCloudCalendarForm.feed_url"
                type="url"
                placeholder="https://pXX-caldav.icloud.com/published/2/..."
              />
            </label>
            <label class="settings-field">
              <span>自动同步间隔</span>
              <input v-model="iCloudCalendarForm.sync_interval_minutes" type="number" min="1" step="1" placeholder="默认 5 分钟" />
            </label>
            <label class="settings-field">
              <span>回溯天数</span>
              <input v-model="iCloudCalendarForm.lookback_days" type="number" min="0" step="1" placeholder="默认回溯 7 天" />
            </label>
            <label class="settings-field">
              <span>默认标签</span>
              <input v-model="iCloudCalendarForm.default_tags_text" type="text" placeholder="多个标签用逗号分隔" />
            </label>
            <label class="settings-field full readonly-field">
              <span>最近同步时间</span>
              <input :value="iCloudCalendarForm.last_synced_at || '尚未同步'" type="text" readonly />
            </label>
            <label class="settings-field full readonly-field">
              <span>下次预计同步时间</span>
              <input :value="getNextSyncTime(iCloudCalendarForm)" type="text" readonly />
            </label>
            <label class="settings-field full readonly-field">
              <span>最近错误</span>
              <input :value="iCloudCalendarForm.last_error || '无'" type="text" readonly />
            </label>
          </div>
        </section>

        <section v-else-if="activeSourceProvider === 'imap_email'" class="settings-panel source-editor-panel">
          <div class="settings-panel-head">
            <div>
              <p class="settings-panel-label">邮件收件箱</p>
              <h2>IMAP 邮件任务源</h2>
            </div>
            <div class="settings-inline-row">
              <button
                type="button"
                class="ghost-button compact"
                :disabled="syncingSourceId === imapEmailForm.id || !imapEmailForm.id"
                @click="syncTaskSource('imap_email')"
              >
                {{ syncingSourceId === imapEmailForm.id ? '同步中...' : '立即同步' }}
              </button>
              <button type="button" class="primary-button compact" :disabled="saving" @click="saveTaskSource('imap_email')">保存任务源</button>
            </div>
          </div>

          <div class="settings-feature-grid">
            <label class="settings-toggle-card full">
              <div>
                <strong>启用邮件收件箱导入</strong>
                <p>通过 IMAP 只读扫描邮箱，将邮件转换为任务，不删除邮件，也不会影响其他客户端查看。</p>
              </div>
              <input v-model="imapEmailForm.enabled" type="checkbox" />
            </label>
            <label class="settings-field">
              <span>显示名称</span>
              <input v-model="imapEmailForm.name" type="text" placeholder="例如：Support Inbox" />
            </label>
            <label class="settings-field">
              <span>接收清单</span>
              <select v-model="imapEmailForm.list_id">
                <option value="">请选择清单</option>
                <option v-for="list in lists" :key="list.id" :value="String(list.id)">{{ list.name }}</option>
              </select>
            </label>
            <label class="settings-field">
              <span>IMAP Host</span>
              <input v-model="imapEmailForm.host" type="text" placeholder="例如：imap.gmail.com" />
            </label>
            <label class="settings-field">
              <span>端口</span>
              <input v-model="imapEmailForm.port" type="number" min="1" step="1" placeholder="默认 993" />
            </label>
            <label class="settings-field">
              <span>用户名</span>
              <input v-model="imapEmailForm.username" type="text" placeholder="通常为邮箱地址" />
            </label>
            <label class="settings-field">
              <span>密码</span>
              <input
                v-model="imapEmailForm.password"
                type="password"
                :placeholder="imapEmailForm.password_masked || '输入 IMAP 授权码或密码'"
              />
            </label>
            <label class="settings-field">
              <span>邮箱文件夹</span>
              <input v-model="imapEmailForm.mailbox" type="text" placeholder="默认 INBOX" />
            </label>
            <label class="settings-field">
              <span>自动同步间隔</span>
              <input v-model="imapEmailForm.sync_interval_minutes" type="number" min="1" step="1" placeholder="默认 5 分钟" />
            </label>
            <label class="settings-field">
              <span>单次最多拉取</span>
              <input v-model="imapEmailForm.max_messages_per_sync" type="number" min="1" step="1" placeholder="默认 50 封" />
            </label>
            <label class="settings-field full">
              <span>主题关键字</span>
              <input
                v-model="imapEmailForm.subject_keywords_text"
                type="text"
                placeholder="多个关键字用逗号分隔，仅主题包含关键字时导入"
              />
            </label>
            <label class="settings-field">
              <span>默认标签</span>
              <input v-model="imapEmailForm.default_tags_text" type="text" placeholder="多个标签用逗号分隔" />
            </label>
            <label class="settings-toggle-card full">
              <div>
                <strong>仅导入未读邮件</strong>
                <p>开启后只扫描未读邮件；关闭时会按 UID 增量扫描所有新邮件。</p>
              </div>
              <input v-model="imapEmailForm.unread_only" type="checkbox" />
            </label>
            <label class="settings-field full readonly-field">
              <span>最近同步时间</span>
              <input :value="imapEmailForm.last_synced_at || '尚未同步'" type="text" readonly />
            </label>
            <label class="settings-field full readonly-field">
              <span>下次预计同步时间</span>
              <input :value="getNextSyncTime(imapEmailForm)" type="text" readonly />
            </label>
            <label class="settings-field full readonly-field">
              <span>最近错误</span>
              <input :value="imapEmailForm.last_error || '无'" type="text" readonly />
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
                <p class="settings-panel-label">飞书</p>
                <h2>飞书机器人通知</h2>
              </div>
              <div class="settings-inline-row">
                <button type="button" class="ghost-button compact" :disabled="saving || !feishuForm.enabled" @click="testFeishuConfig">测试发送</button>
                <button type="button" class="primary-button compact" :disabled="saving" @click="saveFeishuConfig">保存飞书</button>
              </div>
            </div>
            <div class="settings-feature-grid single-column">
              <label class="settings-toggle-card full">
                <div>
                  <strong>启用飞书机器人</strong>
                  <p>任务提醒和规划提醒会通过飞书应用机器人发送，默认投递到当前账号邮箱对应的飞书用户。</p>
                </div>
                <input v-model="feishuForm.enabled" type="checkbox" />
              </label>
              <label class="settings-field full">
                <span>App ID</span>
                <input
                  v-model="feishuForm.app_id"
                  type="text"
                  placeholder="请输入飞书应用的 App ID"
                />
              </label>
              <label class="settings-field full">
                <span>App Secret</span>
                <input
                  v-model="feishuForm.app_secret"
                  type="password"
                  :placeholder="feishuForm.has_app_secret ? '已保存旧 Secret，留空则保留' : '请输入飞书应用 Secret'"
                />
              </label>
              <p class="settings-inline-note">发送时会自动使用当前账号邮箱作为飞书接收对象，无需再单独填写 webhook 或 receive_id。</p>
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

        <div class="settings-panel-head settings-subsection-head">
          <div>
            <p class="settings-panel-label">MCP</p>
            <h2>API Token 管理</h2>
          </div>
          <button type="button" class="primary-button compact" :disabled="saving" @click="createMcpToken">创建 Token</button>
        </div>

        <div class="settings-feature-grid single-column">
          <label class="settings-field full">
            <span>Token 名称</span>
            <input v-model="mcpTokenForm.name" type="text" placeholder="例如：agent-http-prod" />
          </label>
          <label class="settings-field full">
            <span>过期策略</span>
            <input value="永不过期（本期固定）" type="text" readonly />
          </label>
          <div class="settings-field full">
            <span>Scope（默认全选，可取消）</span>
            <div class="settings-feature-grid">
              <label v-for="scope in mcpScopeOptions" :key="scope.value" class="settings-toggle-card">
                <div>
                  <strong>{{ scope.label }}</strong>
                </div>
                <input v-model="mcpTokenForm.scopes" type="checkbox" :value="scope.value" />
              </label>
            </div>
          </div>
          <label v-if="createdMcpTokenPlaintext" class="settings-field full readonly-field">
            <span>一次性明文 Token（离开后无法再次查看）</span>
            <div class="settings-feature-grid single-column">
              <input :value="createdMcpTokenPlaintext" type="text" readonly />
              <button type="button" class="ghost-button compact" @click="copyCreatedMcpToken">复制</button>
              <button type="button" class="ghost-button compact" @click="createdMcpTokenPlaintext = ''">关闭</button>
            </div>
          </label>
        </div>

        <div class="settings-feature-grid single-column">
          <div class="settings-panel-head settings-subsection-head">
            <div>
              <p class="settings-panel-label">列表</p>
              <h2>已有 Token</h2>
            </div>
          </div>
          <p v-if="!mcpTokens.length" class="settings-inline-note">暂未创建 MCP Token。</p>
          <div v-for="item in mcpTokens" :key="item.id" class="task-source-card">
            <div class="source-card-head">
              <div>
                <h3>{{ item.name }}</h3>
                <p class="settings-inline-note">{{ item.token_masked || '已隐藏' }}</p>
              </div>
              <button
                type="button"
                class="danger-button compact"
                :disabled="saving || item.status === 'revoked'"
                @click="revokeMcpToken(item.id)"
              >
                {{ item.status === 'revoked' ? '已吊销' : '吊销' }}
              </button>
            </div>
            <div class="settings-overview-pills">
              <span class="settings-overview-pill">状态：{{ item.status }}</span>
              <span class="settings-overview-pill">最近使用：{{ formatDateTimeLabel(item.last_used_at) || '暂无' }}</span>
              <span class="settings-overview-pill">创建时间：{{ formatDateTimeLabel(item.created_at) || '未知' }}</span>
              <span class="settings-overview-pill">过期：{{ item.expires_at ? formatDateTimeLabel(item.expires_at) : '永不过期' }}</span>
            </div>
            <p class="settings-inline-note">Scopes：{{ (item.scopes || []).join(', ') || '无' }}</p>
          </div>
        </div>
      </article>

      <article v-else-if="activeSection === 'planning'" class="settings-panel active-panel">
        <div class="settings-panel-head">
          <div>
            <p class="settings-panel-label">规划偏好</p>
            <h2>工作与学习节律</h2>
          </div>
          <button type="button" class="primary-button compact" :disabled="saving" @click="saveUserPreferences">保存偏好</button>
        </div>

        <div class="settings-feature-grid">
          <label class="settings-toggle-card full">
            <div>
              <strong>开启偏好学习</strong>
              <p>基于历史任务时间分布分析你的工作与学习节律，并在规划时传给大模型。</p>
            </div>
            <input v-model="planningForm.learning_enabled" type="checkbox" />
          </label>
          <label class="settings-field">
            <span>规划周期</span>
            <select v-model="planningForm.planning_horizon_days">
              <option :value="1">一日规划</option>
              <option :value="3">三日规划</option>
              <option :value="5">五日规划</option>
            </select>
          </label>
          <label class="settings-field">
            <span>每周开始</span>
            <select v-model="planningForm.week_start_day">
              <option value="monday">周一</option>
              <option value="sunday">周日</option>
            </select>
          </label>
          <label class="settings-field">
            <span>今日计划弹窗开始</span>
            <input v-model="planningForm.daily_ritual_prompt_start" type="time" />
          </label>
          <label class="settings-field">
            <span>今日计划弹窗结束</span>
            <input v-model="planningForm.daily_ritual_prompt_end" type="time" />
          </label>
          <label class="settings-field">
            <span>晚间收尾弹窗开始</span>
            <input v-model="planningForm.evening_ritual_prompt_start" type="time" />
          </label>
          <label class="settings-field">
            <span>晚间收尾弹窗结束</span>
            <input v-model="planningForm.evening_ritual_prompt_end" type="time" />
          </label>
          <label class="settings-field">
            <span>上午工作开始</span>
            <input v-model="planningForm.weekday_work_morning_start" type="time" />
          </label>
          <label class="settings-field">
            <span>上午工作结束</span>
            <input v-model="planningForm.weekday_work_morning_end" type="time" />
          </label>
          <label class="settings-field">
            <span>下午工作开始</span>
            <input v-model="planningForm.weekday_work_afternoon_start" type="time" />
          </label>
          <label class="settings-field">
            <span>下午工作结束</span>
            <input v-model="planningForm.weekday_work_afternoon_end" type="time" />
          </label>
          <label class="settings-field">
            <span>学习核心开始</span>
            <input v-model="planningForm.weekday_study_start" type="time" />
          </label>
          <label class="settings-field">
            <span>学习核心结束</span>
            <input v-model="planningForm.weekday_study_end" type="time" />
          </label>
          <label class="settings-field">
            <span>周末娱乐开始</span>
            <input v-model="planningForm.weekend_leisure_start" type="time" />
          </label>
          <label class="settings-field">
            <span>周末娱乐结束</span>
            <input v-model="planningForm.weekend_leisure_end" type="time" />
          </label>
          <label class="settings-field">
            <span>节假日娱乐开始</span>
            <input v-model="planningForm.holiday_leisure_start" type="time" />
          </label>
          <label class="settings-field">
            <span>节假日娱乐结束</span>
            <input v-model="planningForm.holiday_leisure_end" type="time" />
          </label>
          <label class="settings-field full">
            <span>额外说明</span>
            <textarea v-model="planningForm.planning_notes" rows="4" placeholder="例如：午休尽量保留 12:00-13:30；周三晚上适合学习；周末上午保留家庭时间"></textarea>
          </label>
          <label class="settings-field full readonly-field">
            <span>最近学习摘要</span>
            <textarea :value="planningForm.last_learning_summary || '尚未生成学习摘要'" rows="3" readonly></textarea>
          </label>
          <label class="settings-field full readonly-field">
            <span>最近学习时间</span>
            <input :value="planningForm.last_learned_at || '暂无'" type="text" readonly />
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
              <option value="deepseek">deepseek</option>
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
