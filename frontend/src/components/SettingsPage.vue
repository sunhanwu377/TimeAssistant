<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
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
})

const emit = defineEmits(['back', 'logout', 'configs-updated'])

const sections = [
  { id: 'account', label: '账号设置', caption: 'Profile' },
  { id: 'notify', label: '通知组件', caption: 'Notify' },
  { id: 'webhook', label: 'Webhook', caption: 'Webhook' },
  { id: 'llm', label: 'LLM 设置', caption: 'LLM' },
]

const activeSection = ref('notify')
const loading = ref(false)
const saving = ref(false)
const message = ref('')
const error = ref('')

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

const webhookForm = reactive({
  enabled: false,
  provider: 'memos',
  list_id: '',
  webhook_url: '',
  endpoint_token_masked: '',
  default_tags_text: '',
  secret: '',
  secret_masked: '',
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

const sectionMeta = computed(() => {
  if (activeSection.value === 'account') {
    return {
      title: '账号设置',
      description: '管理当前账号的基础身份信息，并在这里修改登录密码。',
      bullets: [
        '用户名和邮箱当前仍为只读展示，避免误改登录标识。',
        '密码修改需要先验证当前密码，新密码至少 8 位。',
      ],
    }
  }
  if (activeSection.value === 'notify') {
    return {
      title: '通知组件',
      description: '启用 Bark、邮箱、Gotify 等提醒通道，并把配置安全保存到数据库。',
      bullets: [
        'Bark 通过 `/notify-configs/bark` 存储到 `notification_configs`。',
        '邮箱 SMTP 配置支持密码掩码保留和多收件人通知。',
        'Gotify 适合自建消息网关场景，支持服务地址、应用 token 与优先级。',
      ],
    }
  }
  if (activeSection.value === 'webhook') {
    return {
      title: 'Webhook',
      description: '把外部系统回调接入指定清单，用于任务同步和自动入库。',
      bullets: [
        '当前前端按 `memos` 集成展示。',
        '回调 Token 和 Secret 都支持掩码显示与保留更新。',
      ],
    }
  }
  return {
    title: 'LLM 设置',
    description: '管理模型、Base URL、API Key 与智能能力开关。',
    bullets: [
      'API Key 在更新时支持留空保留旧值。',
      '适合后续继续接摘要、规划建议等功能。',
    ],
  }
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

async function loadWebhookConfig() {
  try {
    const data = await request('/api/webhook-configs/memos')
    webhookForm.enabled = data.enabled
    webhookForm.list_id = String(data.list_id || '')
    webhookForm.webhook_url = data.webhook_url || ''
    webhookForm.endpoint_token_masked = data.endpoint_token_masked || ''
    webhookForm.default_tags_text = Array.isArray(data.config.default_tags)
      ? data.config.default_tags.join(', ')
      : ''
    webhookForm.secret = ''
    webhookForm.secret_masked = data.config.secret || ''
  } catch (err) {
    if (String(err.message).includes('not found')) {
      webhookForm.enabled = false
      webhookForm.list_id = props.lists[0] ? String(props.lists[0].id) : ''
      webhookForm.webhook_url = ''
      webhookForm.endpoint_token_masked = ''
      webhookForm.default_tags_text = ''
      webhookForm.secret = ''
      webhookForm.secret_masked = ''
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
    await Promise.all([loadBarkConfig(), loadEmailConfig(), loadGotifyConfig(), loadWebhookConfig(), loadLlmConfig()])
  } catch (err) {
    setError(err.message)
  } finally {
    loading.value = false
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

async function saveWebhookConfig() {
  if (!webhookForm.list_id) {
    setError('请先选择一个接收清单')
    return
  }

  saving.value = true
  try {
    const tags = webhookForm.default_tags_text
      .split(',')
      .map((item) => item.trim())
      .filter(Boolean)
    await request('/api/webhook-configs/memos', {
      method: 'PUT',
      body: JSON.stringify({
        enabled: webhookForm.enabled,
        list_id: Number(webhookForm.list_id),
        config: {
          default_tags: tags,
          secret: webhookForm.secret,
        },
      }),
    })
    await loadWebhookConfig()
    setMessage('Webhook 配置已保存')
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
</script>

<template>
  <main class="settings-shell settings-shell-triple">
    <aside class="settings-side settings-sidebar">
      <div class="settings-brand">
        <BrandLogo label="TimeAssistant" :size="28" />
      </div>

      <div class="settings-sidebar-group settings-sidebar-nav">
        <p class="settings-nav-label">配置项</p>
        <button
          v-for="section in sections"
          :key="section.id"
          type="button"
          class="settings-sidebar-item"
          :class="{ active: activeSection === section.id }"
          @click="activeSection = section.id"
        >
          <span>{{ section.label }}</span>
          <small>{{ section.caption }}</small>
        </button>
      </div>

      <div class="settings-sidebar-group settings-sidebar-actions">
        <p class="settings-nav-label">快捷入口</p>
        <button type="button" class="ghost-button wide" @click="emit('back')">返回任务</button>
        <button type="button" class="ghost-button wide" @click="emit('logout')">退出登录</button>
      </div>
    </aside>

    <section class="settings-detail">
      <div class="settings-detail-head">
        <div>
          <p class="settings-panel-label">{{ sectionMeta.title }}</p>
          <h1>{{ sectionMeta.title }}</h1>
        </div>
        <p v-if="loading" class="settings-inline-note">正在加载配置...</p>
      </div>

      <p v-if="message" class="feedback success slim">{{ message }}</p>
      <p v-if="error" class="feedback error slim">{{ error }}</p>

      <article v-if="activeSection === 'account'" class="settings-panel active-panel">
        <div class="settings-panel-head">
          <div>
            <p class="settings-panel-label">Account</p>
            <h2>账号设置</h2>
          </div>
        </div>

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
            <p class="settings-panel-label">Security</p>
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

      <article v-else-if="activeSection === 'notify'" class="settings-panel active-panel">
        <div class="settings-panel-head">
          <div>
            <p class="settings-panel-label">Notifications</p>
            <h2>通知组件配置</h2>
          </div>
        </div>

        <div class="notify-provider-stack">
          <section class="notify-provider-card">
            <div class="settings-panel-head notify-provider-head">
              <div>
                <p class="settings-panel-label">Bark</p>
                <h3>Bark 推送</h3>
              </div>
              <button type="button" class="primary-button compact" :disabled="saving" @click="saveBarkConfig">保存 Bark</button>
            </div>

            <div class="settings-feature-grid single-column">
              <label class="settings-toggle-card full">
                <div>
                  <strong>启用 Bark</strong>
                  <p>开启后，任务提醒会通过 Bark 推送到你的设备。</p>
                </div>
                <input v-model="barkForm.enabled" type="checkbox" />
              </label>
              <label class="settings-field full">
                <span>Base URL</span>
                <input v-model="barkForm.base_url" type="url" placeholder="https://api.day.app" />
              </label>
              <label class="settings-field full">
                <span>Device Key</span>
                <input
                  v-model="barkForm.device_key"
                  type="text"
                  :placeholder="barkForm.device_key_masked || '请输入 Bark Device Key'"
                />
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
                <p class="settings-panel-label">Email</p>
                <h3>邮箱通知</h3>
              </div>
              <button type="button" class="primary-button compact" :disabled="saving" @click="saveEmailConfig">保存邮箱</button>
            </div>

            <div class="settings-feature-grid">
              <label class="settings-toggle-card full">
                <div>
                  <strong>启用邮箱通知</strong>
                  <p>任务提醒将使用 SMTP 发送富文本邮件给一个或多个收件人。</p>
                </div>
                <input v-model="emailForm.enabled" type="checkbox" />
              </label>
              <label class="settings-field">
                <span>SMTP Host</span>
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
                <h3>Gotify 推送</h3>
              </div>
              <button type="button" class="primary-button compact" :disabled="saving" @click="saveGotifyConfig">保存 Gotify</button>
            </div>

            <div class="settings-feature-grid">
              <label class="settings-toggle-card full">
                <div>
                  <strong>启用 Gotify</strong>
                  <p>开启后，任务提醒会通过 Gotify 消息中心推送到你的自建服务。</p>
                </div>
                <input v-model="gotifyForm.enabled" type="checkbox" />
              </label>
              <label class="settings-field full">
                <span>Base URL</span>
                <input v-model="gotifyForm.base_url" type="url" placeholder="https://gotify.example.com" />
              </label>
              <label class="settings-field full">
                <span>应用 Token</span>
                <input
                  v-model="gotifyForm.token"
                  type="text"
                  :placeholder="gotifyForm.token_masked || '请输入 Gotify Application Token'"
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

      <article v-else-if="activeSection === 'webhook'" class="settings-panel active-panel">
        <div class="settings-panel-head">
          <div>
            <p class="settings-panel-label">Webhook</p>
            <h2>Memos Webhook</h2>
          </div>
          <button type="button" class="primary-button compact" :disabled="saving" @click="saveWebhookConfig">保存 Webhook</button>
        </div>

        <div class="settings-feature-grid single-column">
          <label class="settings-toggle-card full">
            <div>
              <strong>启用 Webhook</strong>
              <p>使用 Memos 回调把内容同步到 TimeAssistant 指定清单。</p>
            </div>
            <input v-model="webhookForm.enabled" type="checkbox" />
          </label>
          <label class="settings-field full">
            <span>接收清单</span>
            <select v-model="webhookForm.list_id">
              <option value="">请选择清单</option>
              <option v-for="list in lists" :key="list.id" :value="String(list.id)">{{ list.name }}</option>
            </select>
          </label>
          <label class="settings-field full">
            <span>默认标签</span>
            <input v-model="webhookForm.default_tags_text" type="text" placeholder="多个标签用逗号分隔" />
          </label>
          <label class="settings-field full">
            <span>Secret</span>
            <input
              v-model="webhookForm.secret"
              type="text"
              :placeholder="webhookForm.secret_masked || '可选，用于外部签名校验'"
            />
          </label>
          <label class="settings-field full readonly-field">
            <span>回调地址</span>
            <input :value="webhookForm.webhook_url || '保存后生成'" type="text" readonly />
          </label>
          <label class="settings-field full readonly-field">
            <span>Endpoint Token</span>
            <input :value="webhookForm.endpoint_token_masked || '保存后生成'" type="text" readonly />
          </label>
        </div>
      </article>

      <article v-else class="settings-panel active-panel">
        <div class="settings-panel-head">
          <div>
            <p class="settings-panel-label">LLM</p>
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
            <span>Provider</span>
            <select v-model="llmForm.provider">
              <option value="openai_compatible">openai_compatible</option>
            </select>
          </label>
          <label class="settings-field">
            <span>模型</span>
            <input v-model="llmForm.model_name" type="text" />
          </label>
          <label class="settings-field full">
            <span>API Base</span>
            <input v-model="llmForm.api_base" type="url" />
          </label>
          <label class="settings-field full">
            <span>API Key</span>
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

    <aside class="settings-summary">
      <article class="settings-summary-card">
        <p class="settings-panel-label">Overview</p>
        <h2>{{ sectionMeta.title }}</h2>
        <p>{{ sectionMeta.description }}</p>
      </article>

      <article class="settings-summary-card">
        <p class="settings-panel-label">当前状态</p>
        <dl class="settings-summary-list">
          <div>
            <dt>当前用户</dt>
            <dd>{{ user?.username || '-' }}</dd>
          </div>
          <div>
            <dt>Bark</dt>
            <dd>{{ barkForm.enabled ? '已启用' : '未启用' }}</dd>
          </div>
          <div>
            <dt>邮箱通知</dt>
            <dd>{{ emailForm.enabled ? '已启用' : '未启用' }}</dd>
          </div>
          <div>
            <dt>Gotify</dt>
            <dd>{{ gotifyForm.enabled ? '已启用' : '未启用' }}</dd>
          </div>
          <div>
            <dt>Webhook</dt>
            <dd>{{ webhookForm.enabled ? '已启用' : '未启用' }}</dd>
          </div>
          <div>
            <dt>LLM</dt>
            <dd>{{ llmForm.enabled ? llmForm.model_name : '未启用' }}</dd>
          </div>
        </dl>
      </article>

      <article class="settings-summary-card">
        <p class="settings-panel-label">提示</p>
        <ul class="settings-summary-bullets">
          <li v-for="item in sectionMeta.bullets" :key="item">{{ item }}</li>
        </ul>
      </article>
    </aside>
  </main>
</template>
