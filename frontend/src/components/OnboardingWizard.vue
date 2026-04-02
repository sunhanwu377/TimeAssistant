<script setup>
import { computed, reactive, ref } from 'vue'
import BrandLogo from './BrandLogo.vue'

const apiBase = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, '')

const props = defineProps({
  token: {
    type: String,
    required: true,
  },
})

const emit = defineEmits(['complete', 'skip'])

const currentStep = ref(1)
const totalSteps = 3
const loading = ref(false)
const saving = ref(false)
const error = ref('')

const form = reactive({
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
})

const stepTitle = computed(() => {
  switch (currentStep.value) {
    case 1:
      return '欢迎使用 TimeAssistant'
    case 2:
      return '配置工作时间'
    case 3:
      return '规划偏好确认'
    default:
      return ''
  }
})

const stepDescription = computed(() => {
  switch (currentStep.value) {
    case 1:
      return '让我们先了解你的时间安排，以便更好地为你规划任务。'
    case 2:
      return '设置你的工作时间段，AI 会据此安排任务。'
    case 3:
      return '补充休闲时段和备注，这些信息会帮助后续规划更贴近你的节奏。'
    default:
      return ''
  }
})

const progressPercent = computed(() => {
  return (currentStep.value / totalSteps) * 100
})

function setError(text) {
  error.value = text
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

function nextStep() {
  if (currentStep.value < totalSteps) {
    currentStep.value++
    error.value = ''
  }
}

function prevStep() {
  if (currentStep.value > 1) {
    currentStep.value--
    error.value = ''
  }
}

async function handleComplete() {
  saving.value = true
  try {
    await request('/api/user-preferences', {
      method: 'PUT',
      body: JSON.stringify({
        learning_enabled: false,
        preference: {
          planning_horizon_days: 3,
          week_start_day: form.week_start_day,
          daily_ritual_prompt_start: form.daily_ritual_prompt_start,
          daily_ritual_prompt_end: form.daily_ritual_prompt_end,
          evening_ritual_prompt_start: form.evening_ritual_prompt_start,
          evening_ritual_prompt_end: form.evening_ritual_prompt_end,
          weekday_work_morning_start: form.weekday_work_morning_start,
          weekday_work_morning_end: form.weekday_work_morning_end,
          weekday_work_afternoon_start: form.weekday_work_afternoon_start,
          weekday_work_afternoon_end: form.weekday_work_afternoon_end,
          weekday_study_start: form.weekday_study_start,
          weekday_study_end: form.weekday_study_end,
          weekend_leisure_start: form.weekend_leisure_start,
          weekend_leisure_end: form.weekend_leisure_end,
          holiday_leisure_start: form.holiday_leisure_start,
          holiday_leisure_end: form.holiday_leisure_end,
          planning_notes: form.planning_notes,
        },
      }),
    })
    await request('/api/user-preferences/onboarding-complete', {
      method: 'POST',
    })
    emit('complete')
  } catch (err) {
    setError(err.message)
  } finally {
    saving.value = false
  }
}

async function handleSkip() {
  loading.value = true
  try {
    await request('/api/user-preferences/onboarding-complete', {
      method: 'POST',
    })
    emit('skip')
  } catch (err) {
    setError(err.message)
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div class="onboarding-wizard">
    <header class="onboarding-header">
      <div class="brand">
        <BrandLogo label="TimeAssistant" :size="30" />
      </div>
      <div class="skip-button-wrapper">
        <button type="button" class="ghost-button compact" :disabled="loading || saving" @click="handleSkip">
          跳过引导
        </button>
      </div>
    </header>

    <div class="onboarding-progress">
      <div class="progress-bar">
        <div class="progress-fill" :style="{ width: progressPercent + '%' }"></div>
      </div>
      <span class="progress-text">{{ currentStep }} / {{ totalSteps }}</span>
    </div>

    <main class="onboarding-content">
      <div class="onboarding-card">
        <div class="onboarding-card-head">
          <h1>{{ stepTitle }}</h1>
          <p>{{ stepDescription }}</p>
        </div>

        <p v-if="error" class="feedback error">{{ error }}</p>

        <!-- Step 1: Welcome -->
        <div v-if="currentStep === 1" class="step-content">
          <div class="welcome-features">
            <div class="feature-item">
              <span class="feature-icon">📋</span>
              <div>
                <strong>任务管理</strong>
                <p>统一管理来自 Todoist、滴答清单等来源的任务</p>
              </div>
            </div>
            <div class="feature-item">
              <span class="feature-icon">🤖</span>
              <div>
                <strong>AI 规划</strong>
                <p>基于你的时间偏好智能规划每日任务</p>
              </div>
            </div>
            <div class="feature-item">
              <span class="feature-icon">📊</span>
              <div>
                <strong>周报汇总</strong>
                <p>自动生成周报，总结你的工作与学习成果</p>
              </div>
            </div>
          </div>
        </div>

        <!-- Step 2: Work Time Configuration -->
        <div v-else-if="currentStep === 2" class="step-content">
          <div class="form-grid">
            <label class="field-block">
              <span>每周开始</span>
              <select v-model="form.week_start_day">
                <option value="monday">周一</option>
                <option value="sunday">周日</option>
              </select>
            </label>
            <div class="time-range-row">
              <label class="field-block">
                <span>上午工作开始</span>
                <input v-model="form.weekday_work_morning_start" type="time" />
              </label>
              <label class="field-block">
                <span>上午工作结束</span>
                <input v-model="form.weekday_work_morning_end" type="time" />
              </label>
            </div>
            <div class="time-range-row">
              <label class="field-block">
                <span>下午工作开始</span>
                <input v-model="form.weekday_work_afternoon_start" type="time" />
              </label>
              <label class="field-block">
                <span>下午工作结束</span>
                <input v-model="form.weekday_work_afternoon_end" type="time" />
              </label>
            </div>
            <div class="time-range-row">
              <label class="field-block">
                <span>今日计划弹窗开始</span>
                <input v-model="form.daily_ritual_prompt_start" type="time" />
              </label>
              <label class="field-block">
                <span>今日计划弹窗结束</span>
                <input v-model="form.daily_ritual_prompt_end" type="time" />
              </label>
            </div>
            <div class="time-range-row">
              <label class="field-block">
                <span>晚间收尾弹窗开始</span>
                <input v-model="form.evening_ritual_prompt_start" type="time" />
              </label>
              <label class="field-block">
                <span>晚间收尾弹窗结束</span>
                <input v-model="form.evening_ritual_prompt_end" type="time" />
              </label>
            </div>
            <div class="time-range-row">
              <label class="field-block">
                <span>学习开始</span>
                <input v-model="form.weekday_study_start" type="time" />
              </label>
              <label class="field-block">
                <span>学习结束</span>
                <input v-model="form.weekday_study_end" type="time" />
              </label>
            </div>
          </div>
        </div>

        <!-- Step 3: Summary & Confirmation -->
        <div v-else-if="currentStep === 3" class="step-content">
          <div class="form-grid">
            <div class="time-range-row">
              <label class="field-block">
                <span>周末休闲开始</span>
                <input v-model="form.weekend_leisure_start" type="time" />
              </label>
              <label class="field-block">
                <span>周末休闲结束</span>
                <input v-model="form.weekend_leisure_end" type="time" />
              </label>
            </div>
            <div class="time-range-row">
              <label class="field-block">
                <span>节假日休闲开始</span>
                <input v-model="form.holiday_leisure_start" type="time" />
              </label>
              <label class="field-block">
                <span>节假日休闲结束</span>
                <input v-model="form.holiday_leisure_end" type="time" />
              </label>
            </div>
            <label class="field-block">
              <span>规划备注</span>
              <textarea
                v-model="form.planning_notes"
                rows="4"
                placeholder="例如：午休尽量保留 12:00-13:30；周三晚上适合学习；周末上午保留家庭时间"
              ></textarea>
            </label>
          </div>
          <div class="summary-section">
            <h3>规划偏好确认</h3>
            <div class="summary-grid">
              <div class="summary-item">
                <span class="summary-label">每周开始</span>
                <span class="summary-value">{{ form.week_start_day === 'monday' ? '周一' : '周日' }}</span>
              </div>
              <div class="summary-item">
                <span class="summary-label">上午工作</span>
                <span class="summary-value">{{ form.weekday_work_morning_start }} - {{ form.weekday_work_morning_end }}</span>
              </div>
              <div class="summary-item">
                <span class="summary-label">下午工作</span>
                <span class="summary-value">{{ form.weekday_work_afternoon_start }} - {{ form.weekday_work_afternoon_end }}</span>
              </div>
              <div class="summary-item">
                <span class="summary-label">今日计划弹窗</span>
                <span class="summary-value">{{ form.daily_ritual_prompt_start }} - {{ form.daily_ritual_prompt_end }}</span>
              </div>
              <div class="summary-item">
                <span class="summary-label">晚间收尾弹窗</span>
                <span class="summary-value">{{ form.evening_ritual_prompt_start }} - {{ form.evening_ritual_prompt_end }}</span>
              </div>
              <div class="summary-item">
                <span class="summary-label">学习时段</span>
                <span class="summary-value">{{ form.weekday_study_start }} - {{ form.weekday_study_end }}</span>
              </div>
              <div class="summary-item">
                <span class="summary-label">周末娱乐</span>
                <span class="summary-value">{{ form.weekend_leisure_start }} - {{ form.weekend_leisure_end }}</span>
              </div>
              <div class="summary-item">
                <span class="summary-label">节假日娱乐</span>
                <span class="summary-value">{{ form.holiday_leisure_start }} - {{ form.holiday_leisure_end }}</span>
              </div>
              <div v-if="form.planning_notes" class="summary-item summary-item-notes">
                <span class="summary-label">规划备注</span>
                <span class="summary-value">{{ form.planning_notes }}</span>
              </div>
            </div>
            <p class="summary-note">
              这些设置将帮助 AI 更好地为你规划任务。你随时可以在「设置 - 规划偏好」中修改这些配置。
            </p>
          </div>
        </div>
      </div>
    </main>

    <footer class="onboarding-footer">
      <button
        v-if="currentStep > 1"
        type="button"
        class="ghost-button"
        :disabled="saving"
        @click="prevStep"
      >
        上一步
      </button>
      <div class="footer-spacer"></div>
      <button
        v-if="currentStep < totalSteps"
        type="button"
        class="primary-button"
        @click="nextStep"
      >
        下一步
      </button>
      <button
        v-else
        type="button"
        class="primary-button"
        :disabled="saving"
        @click="handleComplete"
      >
        {{ saving ? '保存中...' : '完成设置' }}
      </button>
    </footer>
  </div>
</template>

<style scoped>
.onboarding-wizard {
  min-height: 100vh;
  display: flex;
  flex-direction: column;
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
}

.onboarding-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 20px 32px;
  color: white;
}

.onboarding-header .brand {
  display: flex;
  align-items: center;
  gap: 8px;
}

.skip-button-wrapper {
  opacity: 0.9;
}

.onboarding-progress {
  display: flex;
  align-items: center;
  gap: 16px;
  padding: 0 32px;
  margin-bottom: 24px;
}

.progress-bar {
  flex: 1;
  height: 6px;
  background: rgba(255, 255, 255, 0.3);
  border-radius: 3px;
  overflow: hidden;
}

.progress-fill {
  height: 100%;
  background: white;
  border-radius: 3px;
  transition: width 0.3s ease;
}

.progress-text {
  color: white;
  font-size: 14px;
  opacity: 0.9;
}

.onboarding-content {
  flex: 1;
  display: flex;
  justify-content: center;
  align-items: flex-start;
  padding: 0 32px 32px;
}

.onboarding-card {
  background: white;
  border-radius: 16px;
  padding: 40px;
  width: 100%;
  max-width: 560px;
  box-shadow: 0 20px 60px rgba(0, 0, 0, 0.15);
}

.onboarding-card-head {
  text-align: center;
  margin-bottom: 32px;
}

.onboarding-card-head h1 {
  font-size: 28px;
  font-weight: 600;
  color: #1a1a2e;
  margin: 0 0 12px;
}

.onboarding-card-head p {
  color: #666;
  margin: 0;
  line-height: 1.6;
}

.step-content {
  margin-top: 24px;
}

.welcome-features {
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.feature-item {
  display: flex;
  align-items: flex-start;
  gap: 16px;
  padding: 16px;
  background: #f8f9fa;
  border-radius: 12px;
}

.feature-icon {
  font-size: 32px;
  line-height: 1;
}

.feature-item div {
  flex: 1;
}

.feature-item strong {
  display: block;
  font-size: 16px;
  color: #1a1a2e;
  margin-bottom: 4px;
}

.feature-item p {
  margin: 0;
  font-size: 14px;
  color: #666;
}

.form-grid {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.time-range-row {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
}

.field-block {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.field-block span {
  font-size: 13px;
  color: #666;
  font-weight: 500;
}

.field-block input,
.field-block select,
.field-block textarea {
  padding: 10px 12px;
  border: 1px solid #e0e0e0;
  border-radius: 8px;
  font-size: 14px;
  color: #1a1a2e;
  background: white;
  font: inherit;
}

.field-block input:focus,
.field-block select:focus,
.field-block textarea:focus {
  outline: none;
  border-color: #667eea;
  box-shadow: 0 0 0 3px rgba(102, 126, 234, 0.1);
}

.field-block textarea {
  resize: vertical;
  min-height: 96px;
}

.summary-section h3 {
  font-size: 18px;
  color: #1a1a2e;
  margin: 0 0 20px;
}

.summary-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
}

.summary-item {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 12px;
  background: #f8f9fa;
  border-radius: 8px;
}

.summary-item-notes {
  grid-column: 1 / -1;
}

.summary-label {
  font-size: 12px;
  color: #888;
}

.summary-value {
  font-size: 14px;
  color: #1a1a2e;
  font-weight: 500;
}

.summary-note {
  margin-top: 20px;
  padding: 12px;
  background: #fff8e6;
  border-radius: 8px;
  font-size: 13px;
  color: #665500;
  line-height: 1.5;
}

.onboarding-footer {
  display: flex;
  align-items: center;
  padding: 24px 32px;
  gap: 12px;
}

.footer-spacer {
  flex: 1;
}

.ghost-button {
  padding: 12px 24px;
  background: transparent;
  border: 1px solid rgba(255, 255, 255, 0.5);
  border-radius: 8px;
  color: white;
  font-size: 14px;
  cursor: pointer;
  transition: all 0.2s;
}

.ghost-button:hover:not(:disabled) {
  background: rgba(255, 255, 255, 0.1);
  border-color: rgba(255, 255, 255, 0.7);
}

.ghost-button:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.primary-button {
  padding: 12px 32px;
  background: white;
  border: none;
  border-radius: 8px;
  color: #667eea;
  font-size: 14px;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.2s;
}

.primary-button:hover:not(:disabled) {
  background: #f0f0f0;
}

.primary-button:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.feedback {
  padding: 12px 16px;
  border-radius: 8px;
  margin-bottom: 16px;
  font-size: 14px;
}

.feedback.error {
  background: #fee2e2;
  color: #dc2626;
}
</style>
