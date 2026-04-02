<script setup>
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import AppRail from './AppRail.vue'
import AppMobileTopbar from './AppMobileTopbar.vue'
import { formatWallClockRange, getTaskRangeForDay, parseDateParts } from '../utils/calendarDateTime.js'

const apiBase = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, '')

const props = defineProps({
  user: { type: Object, default: null },
  token: { type: String, default: '' },
  lists: { type: Array, default: () => [] },
  weeklyGoals: { type: Array, default: () => [] },
  allTasks: { type: Array, default: () => [] },
})

const emit = defineEmits(['navigate-home', 'open-planning', 'open-settings', 'open-task', 'tasks-changed', 'logout'])

const loading = ref(false)
const actionLoading = ref(false)
const message = ref('')
const error = ref('')
const selectedDate = ref(formatDateKey(new Date()))
const todayOverview = ref(null)
const userPreference = ref(null)
const nowTimestamp = ref(Date.now())
let nowTicker = null
const autoPromptShown = reactive({
  morning: '',
  evening: '',
})
const timelineStartHour = 6
const timelineEndHour = 24
const timelineDrag = reactive({
  active: false,
  hasMoved: false,
  mode: 'move',
  pointerId: null,
  itemKey: '',
  taskId: null,
  startY: 0,
  startX: 0,
  startTop: 0,
  top: 0,
  height: 0,
  currentHeight: 0,
  width: '100%',
  left: '0px',
  minuteOffset: 0,
  edgeMinuteOffset: 0,
  suppressClickUntil: 0,
})
const listDrag = reactive({
  active: false,
  taskId: null,
})
const openCapacityMarkerKey = ref('')
const previewTask = ref(null)
const previewOpenPanel = ref('schedule')
const ritualOpen = ref(false)
const ritualMode = ref('morning')
const ritualCardVisibility = reactive({
  morning: true,
  evening: true,
})
const ritualForm = reactive({
  top3TaskIds: [],
  committedTaskIds: [],
  candidateTaskIds: [],
  carryoverDecisions: [],
  taskDecisions: [],
  tomorrowCandidateTaskIds: [],
  tomorrowTop3SeedTaskIds: [],
  reflectionNote: '',
  riskNote: '',
})
const previewForm = reactive({
  title: '',
  list_id: '',
  priority: 'medium',
  weekly_goal_id: '',
  start_at: '',
  due_date: '',
  estimated_duration_minutes: '',
  status: 'pending',
  description: '',
  tags_text: '',
})

const defaultRitualPromptWindow = {
  daily_ritual_prompt_start: '08:00',
  daily_ritual_prompt_end: '12:00',
  evening_ritual_prompt_start: '19:00',
  evening_ritual_prompt_end: '22:00',
}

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

function formatDateTimeShort(value) {
  if (!value) {
    return ''
  }
  const parts = parseDateParts(value)
  if (!parts) {
    return value
  }
  return `${String(parts.hour).padStart(2, '0')}:${String(parts.minute).padStart(2, '0')}`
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

function formatTaskTimeRange(task) {
  return formatWallClockRange(task?.start_at, task?.due_date)
}

function getStatusLabel(value) {
  if (value === 'completed') return '已完成'
  if (value === 'not_started') return '未开始'
  if (value === 'in_progress') return '进行中'
  if (value === 'overdue') return '已逾期'
  return '待处理'
}

function getStatusTone(value) {
  if (value === 'completed') return 'completed'
  if (value === 'not_started') return 'not-started'
  if (value === 'in_progress') return 'in-progress'
  if (value === 'overdue') return 'overdue'
  return 'pending'
}

function getStatusIcon(value) {
  if (value === 'completed') return '✓'
  if (value === 'not_started') return '○'
  if (value === 'in_progress') return '◔'
  if (value === 'overdue') return '!'
  return '•'
}

function getPriorityLabel(value) {
  if (value === 'high') return 'high'
  if (value === 'low') return 'low'
  return 'medium'
}

function getPrioritySelectClass(value) {
  return `priority-${getPriorityLabel(value)}`
}

function getDriftLevelLabel(value) {
  if (value === 'high') return '高风险偏航'
  if (value === 'mild') return '轻度偏航'
  return '状态稳定'
}

function getDriftTypeLabel(value) {
  if (value === 'overload') return '计划过载'
  if (value === 'lagging') return '执行滞后'
  if (value === 'focus_conflict') return '专注时间被挤占'
  if (value === 'buffer_exhausted') return '缓冲耗尽'
  return '偏航'
}

function getRescheduleSuggestionLabel(value) {
  if (value === 'shrink_today') return '收缩今日承诺'
  if (value === 'protect_focus') return '保护专注块'
  if (value === 'create_buffer') return '创建缓冲位'
  return '重排建议'
}

function normalizeTagText(value) {
  return String(value || '')
    .split(/[\s,，#]+/)
    .map((item) => item.trim())
    .filter(Boolean)
}

function parseClockMinutes(value) {
  const match = String(value || '').match(/^(\d{2}):(\d{2})$/)
  if (!match) {
    return 0
  }
  return (Number(match[1]) * 60) + Number(match[2])
}

function shiftDateKey(value, offsetDays) {
  const parts = parseDateParts(value)
  if (!parts) {
    return ''
  }
  const date = new Date(parts.year, parts.month - 1, parts.day)
  date.setDate(date.getDate() + offsetDays)
  return formatDateKey(date)
}

function getCapacitySegments(capacity) {
  return Array.isArray(capacity?.time_windows)
    ? capacity.time_windows.map((window) => ({
        kind: window.kind || 'core_work',
        label: window.label || '时段',
        start: String(window?.start || ''),
        end: String(window?.end || ''),
        duration_minutes: Number(window?.duration_minutes || 0),
        occupied_minutes: Number(window?.occupied_minutes || 0),
        remaining_minutes: Number(window?.remaining_minutes || 0),
        usage_ratio: Number(window?.usage_ratio || 0),
        has_overload: Boolean(window?.has_overload),
      }))
    : []
}

function getCapacityBarStyle(minutes, ratio, minimumPercent = 10) {
  const occupied = Number(minutes || 0)
  const percentage = Number.isFinite(Number(ratio)) ? Math.round(Number(ratio) * 100) : 0
  return {
    width: `${Math.min(100, Math.max(occupied > 0 ? minimumPercent : 0, percentage))}%`,
    minWidth: occupied > 0 ? '12px' : '0',
  }
}

function getTaskIdLabel(task) {
  const taskId = Number(task?.id || 0)
  return taskId > 0 ? `#${taskId}` : '#-'
}

function getTaskMarkerStyle(task) {
  const palette = ['#3650cf', '#2f855a', '#b7791f', '#b83280', '#0f766e', '#c05621']
  const raw = String(task?.list_id ?? task?.id ?? '0')
  let hash = 0
  for (const char of raw) {
    hash = ((hash * 31) + char.charCodeAt(0)) >>> 0
  }
  const accent = palette[hash % palette.length]
  return {
    '--marker-accent': accent,
    '--marker-border': accent,
  }
}

function hexToRgba(hex, alpha) {
  const value = String(hex || '').replace('#', '')
  if (!/^[0-9a-fA-F]{6}$/.test(value)) {
    return `rgba(54, 80, 207, ${alpha})`
  }
  const red = Number.parseInt(value.slice(0, 2), 16)
  const green = Number.parseInt(value.slice(2, 4), 16)
  const blue = Number.parseInt(value.slice(4, 6), 16)
  return `rgba(${red}, ${green}, ${blue}, ${alpha})`
}

function getDailyCapacityMarkers(capacity, tasks) {
  const dateKey = String(capacity?.date || '')
  if (!dateKey) {
    return []
  }
  return (tasks || [])
    .map((task) => {
      const range = getTaskRangeForDay(task, dateKey)
      if (!range) {
        return null
      }
      return {
        key: `${dateKey}-${task.id}-day`,
        task,
        left: (Math.min(Math.max(range.startMinutes, 0), 1439) / 1440) * 100,
      }
    })
    .filter(Boolean)
}

function toggleCapacityMarker(key) {
  openCapacityMarkerKey.value = openCapacityMarkerKey.value === key ? '' : key
}

function isCapacityMarkerOpen(key) {
  return openCapacityMarkerKey.value === key
}

function clampTimelineTop(value) {
  const minimum = 0
  const maximum = ((timelineEndHour - timelineStartHour) * 56) - getTimelineMinimumHeight()
  return Math.min(maximum, Math.max(minimum, value))
}

function getCalendarPixelsPerMinute() {
  return 56 / 60
}

function getCalendarSnapMinutes() {
  return 5
}

function getTimelineMinimumHeight() {
  return getCalendarPixelsPerMinute() * getCalendarSnapMinutes()
}

function snapMinutes(minutes) {
  return Math.round(minutes / getCalendarSnapMinutes()) * getCalendarSnapMinutes()
}

function topToDateTimeText(top) {
  const minutesFromMidnight = (timelineStartHour * 60) + snapMinutes((clampTimelineTop(top) / 56) * 60)
  const hours = Math.floor(minutesFromMidnight / 60)
  const minutes = minutesFromMidnight % 60
  return `${selectedDate.value}T${String(hours).padStart(2, '0')}:${String(minutes).padStart(2, '0')}:00`
}

function buildSchedulePayloadForTop(task, top) {
  const nextStartAt = topToDateTimeText(top)
  let nextDueDate = task?.due_date || null
  if (task?.start_at && task?.due_date) {
    const currentStart = parseDateTime(task.start_at)
    const currentDue = parseDateTime(task.due_date)
    const nextStart = parseDateTime(nextStartAt)
    if (currentStart && currentDue && nextStart) {
      const durationMinutes = Math.max(15, Math.round((currentDue.getTime() - currentStart.getTime()) / (60 * 1000)))
      nextDueDate = toLocalDateTimeText(new Date(nextStart.getTime() + (durationMinutes * 60 * 1000)))
    }
  } else {
    const nextStart = parseDateTime(nextStartAt)
    if (nextStart) {
      nextDueDate = toLocalDateTimeText(new Date(nextStart.getTime() + (Number(task?.estimated_duration_minutes || 30) * 60 * 1000)))
    }
  }
  return {
    start_at: nextStartAt,
    due_date: nextDueDate,
  }
}

function buildSchedulePayloadForRange(top, height) {
  const pixelsPerMinute = getCalendarPixelsPerMinute()
  const startMinutes = (timelineStartHour * 60) + Math.round(top / pixelsPerMinute)
  const endMinutes = Math.max(
    startMinutes + getCalendarSnapMinutes(),
    (timelineStartHour * 60) + Math.round((top + height) / pixelsPerMinute),
  )
  return {
    start_at: `${selectedDate.value}T${String(Math.floor(startMinutes / 60)).padStart(2, '0')}:${String(startMinutes % 60).padStart(2, '0')}:00`,
    due_date: `${selectedDate.value}T${String(Math.floor(endMinutes / 60)).padStart(2, '0')}:${String(endMinutes % 60).padStart(2, '0')}:00`,
  }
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

async function loadUserPreference() {
  if (!props.token) {
    return
  }
  try {
    userPreference.value = await request('/api/user-preferences')
  } catch {
    userPreference.value = null
  }
}

function shiftDate(offset) {
  selectedDate.value = shiftDateKey(selectedDate.value, offset)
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
  return [
    value.getFullYear(),
    String(value.getMonth() + 1).padStart(2, '0'),
    String(value.getDate()).padStart(2, '0'),
  ].join('-') + `T${String(value.getHours()).padStart(2, '0')}:${String(value.getMinutes()).padStart(2, '0')}:${String(value.getSeconds()).padStart(2, '0')}`
}

function toDateTimeLocalInputValue(value) {
  if (!value) {
    return ''
  }
  const parsed = parseDateTime(value)
  if (!parsed) {
    return ''
  }
  return [
    parsed.getFullYear(),
    String(parsed.getMonth() + 1).padStart(2, '0'),
    String(parsed.getDate()).padStart(2, '0'),
  ].join('-') + `T${String(parsed.getHours()).padStart(2, '0')}:${String(parsed.getMinutes()).padStart(2, '0')}`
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

async function updateTaskSchedule(taskId, payload, successMessage = '任务时间已更新') {
  actionLoading.value = true
  message.value = ''
  error.value = ''
  try {
    await request(`/api/tasks/${taskId}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    })
    message.value = successMessage
    await loadTodayOverview()
    emit('tasks-changed')
  } catch (requestError) {
    error.value = requestError.message
  } finally {
    actionLoading.value = false
  }
}

function getTimelineTopFromPointer(event, container) {
  const rect = container?.getBoundingClientRect?.()
  if (!rect) {
    return 0
  }
  const offsetY = event.clientY - rect.top
  return clampTimelineTop(offsetY)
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

function getRitualPayload(mode = ritualMode.value) {
  return mode === 'evening'
    ? (todayOverview.value?.evening_ritual || {})
    : (todayOverview.value?.daily_ritual || {})
}

function buildInitialRitualForm(mode = 'morning') {
  ritualMode.value = mode
  const payload = getRitualPayload(mode)
  const run = payload?.run || null
  ritualForm.top3TaskIds = []
  ritualForm.committedTaskIds = []
  ritualForm.candidateTaskIds = []
  ritualForm.carryoverDecisions = []
  ritualForm.taskDecisions = []
  ritualForm.tomorrowCandidateTaskIds = []
  ritualForm.tomorrowTop3SeedTaskIds = []
  ritualForm.reflectionNote = String(run?.reflection_note || '')
  ritualForm.riskNote = String(run?.risk_note || '')

  if (mode === 'evening') {
    const candidateTaskIds = Array.isArray(payload?.tomorrow_candidate_tasks)
      ? payload.tomorrow_candidate_tasks.map((item) => Number(item.id)).filter(Boolean)
      : []
    const taskDecisions = Array.isArray(payload?.unfinished_tasks)
      ? payload.unfinished_tasks.map((item) => ({
          task_id: Number(item.id),
          decision_type: 'carryover',
          target_date: shiftDateKey(selectedDate.value, 1),
        }))
      : []
    ritualForm.tomorrowCandidateTaskIds = Array.isArray(run?.tomorrow_candidate_task_ids) && run.tomorrow_candidate_task_ids.length
      ? run.tomorrow_candidate_task_ids.map((item) => Number(item))
      : candidateTaskIds
    ritualForm.tomorrowTop3SeedTaskIds = Array.isArray(run?.tomorrow_top3_seed_task_ids) && run.tomorrow_top3_seed_task_ids.length
      ? run.tomorrow_top3_seed_task_ids.map((item) => Number(item))
      : ritualForm.tomorrowCandidateTaskIds.slice(0, Math.min(3, ritualForm.tomorrowCandidateTaskIds.length))
    ritualForm.taskDecisions = Array.isArray(run?.decisions) && run.decisions.length
      ? run.decisions.map((item) => ({
          task_id: Number(item.task_id),
          decision_type: String(item.decision_type || 'carryover'),
          target_date: item.target_date || shiftDateKey(selectedDate.value, 1),
        }))
      : taskDecisions
    return
  }

  const candidateTaskIds = Array.isArray(payload?.candidate_tasks)
    ? payload.candidate_tasks.map((item) => Number(item.id)).filter(Boolean)
    : []
  const carryoverDecisions = Array.isArray(payload?.carryover_tasks)
    ? payload.carryover_tasks.map((item) => ({
        task_id: Number(item.id),
        decision_type: 'carryover',
        target_date: selectedDate.value,
      }))
    : []
  ritualForm.top3TaskIds = Array.isArray(run?.top3_task_ids) && run.top3_task_ids.length
    ? run.top3_task_ids.map((item) => Number(item))
    : candidateTaskIds.slice(0, Math.min(3, candidateTaskIds.length))
  ritualForm.committedTaskIds = Array.isArray(run?.committed_task_ids) && run.committed_task_ids.length
    ? run.committed_task_ids.map((item) => Number(item))
    : [...ritualForm.top3TaskIds]
  ritualForm.candidateTaskIds = Array.isArray(run?.candidate_task_ids) && run.candidate_task_ids.length
    ? run.candidate_task_ids.map((item) => Number(item))
    : candidateTaskIds
  ritualForm.carryoverDecisions = Array.isArray(run?.decisions) && run.decisions.length
    ? run.decisions.map((item) => ({
        task_id: Number(item.task_id),
        decision_type: String(item.decision_type || 'carryover'),
        target_date: item.target_date || shiftDateKey(selectedDate.value, 1),
      }))
    : carryoverDecisions
}

function openRitualModal(mode = 'morning') {
  buildInitialRitualForm(mode)
  ritualOpen.value = true
}

function openCollapsedRitual(mode = 'morning') {
  if (mode === 'evening') {
    ritualCardVisibility.evening = true
    return
  }
  ritualCardVisibility.morning = true
}

function collapseRitualCard(mode = 'morning') {
  if (mode === 'evening') {
    ritualCardVisibility.evening = false
    return
  }
  ritualCardVisibility.morning = false
}

function closeRitualModal() {
  ritualOpen.value = false
}

function hasRitualTask(taskId, collection) {
  return collection.includes(Number(taskId))
}

function toggleRitualTop3(taskId) {
  const normalizedId = Number(taskId)
  if (!normalizedId) {
    return
  }
  if (hasRitualTask(normalizedId, ritualForm.top3TaskIds)) {
    ritualForm.top3TaskIds = ritualForm.top3TaskIds.filter((item) => item !== normalizedId)
    return
  }
  if (ritualForm.top3TaskIds.length >= 3) {
    ritualForm.top3TaskIds = [...ritualForm.top3TaskIds.slice(1), normalizedId]
  } else {
    ritualForm.top3TaskIds = [...ritualForm.top3TaskIds, normalizedId]
  }
  if (!hasRitualTask(normalizedId, ritualForm.committedTaskIds)) {
    ritualForm.committedTaskIds = [...ritualForm.committedTaskIds, normalizedId]
  }
}

function toggleRitualCommitted(taskId) {
  const normalizedId = Number(taskId)
  if (!normalizedId) {
    return
  }
  if (hasRitualTask(normalizedId, ritualForm.committedTaskIds)) {
    ritualForm.committedTaskIds = ritualForm.committedTaskIds.filter((item) => item !== normalizedId)
    ritualForm.top3TaskIds = ritualForm.top3TaskIds.filter((item) => item !== normalizedId)
    return
  }
  ritualForm.committedTaskIds = [...ritualForm.committedTaskIds, normalizedId]
}

function toggleTomorrowCandidate(taskId) {
  const normalizedId = Number(taskId)
  if (!normalizedId) {
    return
  }
  if (hasRitualTask(normalizedId, ritualForm.tomorrowCandidateTaskIds)) {
    ritualForm.tomorrowCandidateTaskIds = ritualForm.tomorrowCandidateTaskIds.filter((item) => item !== normalizedId)
    ritualForm.tomorrowTop3SeedTaskIds = ritualForm.tomorrowTop3SeedTaskIds.filter((item) => item !== normalizedId)
    return
  }
  ritualForm.tomorrowCandidateTaskIds = [...ritualForm.tomorrowCandidateTaskIds, normalizedId]
}

function toggleTomorrowTop3Seed(taskId) {
  const normalizedId = Number(taskId)
  if (!normalizedId) {
    return
  }
  if (hasRitualTask(normalizedId, ritualForm.tomorrowTop3SeedTaskIds)) {
    ritualForm.tomorrowTop3SeedTaskIds = ritualForm.tomorrowTop3SeedTaskIds.filter((item) => item !== normalizedId)
    return
  }
  if (ritualForm.tomorrowTop3SeedTaskIds.length >= 3) {
    ritualForm.tomorrowTop3SeedTaskIds = [...ritualForm.tomorrowTop3SeedTaskIds.slice(1), normalizedId]
  } else {
    ritualForm.tomorrowTop3SeedTaskIds = [...ritualForm.tomorrowTop3SeedTaskIds, normalizedId]
  }
  if (!hasRitualTask(normalizedId, ritualForm.tomorrowCandidateTaskIds)) {
    ritualForm.tomorrowCandidateTaskIds = [...ritualForm.tomorrowCandidateTaskIds, normalizedId]
  }
}

function updateTaskDecision(taskId, decisionType) {
  const normalizedId = Number(taskId)
  const nextTargetDate = decisionType === 'defer' ? shiftDateKey(selectedDate.value, 2) : shiftDateKey(selectedDate.value, 1)
  const current = ritualForm.taskDecisions.find((item) => Number(item.task_id) === normalizedId)
  if (current) {
    current.decision_type = decisionType
    current.target_date = nextTargetDate
    return
  }
  ritualForm.taskDecisions = [
    ...ritualForm.taskDecisions,
    {
      task_id: normalizedId,
      decision_type: decisionType,
      target_date: nextTargetDate,
    },
  ]
}

function updateCarryoverDecision(taskId, decisionType) {
  const normalizedId = Number(taskId)
  const nextTargetDate = decisionType === 'defer' ? shiftDateKey(selectedDate.value, 1) : selectedDate.value
  const current = ritualForm.carryoverDecisions.find((item) => Number(item.task_id) === normalizedId)
  if (current) {
    current.decision_type = decisionType
    current.target_date = nextTargetDate
    return
  }
  ritualForm.carryoverDecisions = [
    ...ritualForm.carryoverDecisions,
    {
      task_id: normalizedId,
      decision_type: decisionType,
      target_date: nextTargetDate,
    },
  ]
}

function getTaskDecision(taskId, fallbackDate = shiftDateKey(selectedDate.value, 1)) {
  return ritualForm.taskDecisions.find((item) => Number(item.task_id) === Number(taskId)) || {
    task_id: Number(taskId),
    decision_type: 'carryover',
    target_date: fallbackDate,
  }
}

function getCarryoverDecision(taskId) {
  return ritualForm.carryoverDecisions.find((item) => Number(item.task_id) === Number(taskId)) || {
    task_id: Number(taskId),
    decision_type: 'carryover',
    target_date: selectedDate.value,
  }
}

function buildRitualPayload() {
  if (ritualMode.value === 'evening') {
    return {
      date: selectedDate.value,
      mode: 'evening',
      reflection_note: ritualForm.reflectionNote.trim(),
      risk_note: ritualForm.riskNote.trim(),
      tomorrow_candidate_task_ids: ritualForm.tomorrowCandidateTaskIds,
      tomorrow_top3_seed_task_ids: ritualForm.tomorrowTop3SeedTaskIds,
      task_decisions: ritualForm.taskDecisions.map((item) => ({
        task_id: Number(item.task_id),
        decision_type: String(item.decision_type || 'carryover'),
        target_date: item.target_date || shiftDateKey(selectedDate.value, 1),
      })),
    }
  }
  return {
    date: selectedDate.value,
    mode: 'morning',
    top3_task_ids: ritualForm.top3TaskIds,
    committed_task_ids: ritualForm.committedTaskIds,
    candidate_task_ids: ritualForm.candidateTaskIds,
    carryover_decisions: ritualForm.carryoverDecisions.map((item) => ({
      task_id: Number(item.task_id),
      decision_type: String(item.decision_type || 'carryover'),
      target_date: item.target_date || selectedDate.value,
    })),
  }
}

async function saveRitualDraft() {
  actionLoading.value = true
  message.value = ''
  error.value = ''
  try {
    await request('/api/tasks/daily-ritual', {
      method: 'PUT',
      body: JSON.stringify(buildRitualPayload()),
    })
    message.value = ritualMode.value === 'evening' ? '晚间收尾草稿已保存' : '今日计划草稿已保存'
    ritualOpen.value = false
    await loadTodayOverview()
  } catch (requestError) {
    error.value = requestError.message
  } finally {
    actionLoading.value = false
  }
}

async function completeRitual() {
  actionLoading.value = true
  message.value = ''
  error.value = ''
  try {
    await request('/api/tasks/daily-ritual/complete', {
      method: 'POST',
      body: JSON.stringify(buildRitualPayload()),
    })
    message.value = ritualMode.value === 'evening' ? '晚间收尾已确认' : '今日计划已确认'
    ritualOpen.value = false
    await loadTodayOverview()
  } catch (requestError) {
    error.value = requestError.message
  } finally {
    actionLoading.value = false
  }
}

async function completeDriftCard() {
  actionLoading.value = true
  message.value = ''
  error.value = ''
  try {
    await request('/api/tasks/daily-ritual/drift/complete', {
      method: 'POST',
      body: JSON.stringify({ date: selectedDate.value }),
    })
    message.value = '偏航建议已标记为完成'
    await loadTodayOverview()
  } catch (requestError) {
    error.value = requestError.message
  } finally {
    actionLoading.value = false
  }
}

function buildTimeAxisTaskLayouts(items, dayKey) {
  const visibleStartMinutes = timelineStartHour * 60
  const visibleEndMinutes = timelineEndHour * 60
  const candidates = items
    .map((item) => {
      const taskLike = {
        start_at: item.start_at,
        due_date: item.due_date,
        estimated_duration_minutes: item.estimated_duration_minutes,
      }
      const range = getTaskRangeForDay(taskLike, dayKey)
      if (!range) {
        return null
      }
      const startMinutes = Math.max(visibleStartMinutes, range.startMinutes)
      const endMinutes = Math.min(visibleEndMinutes, range.endMinutes)
      if (endMinutes <= startMinutes) {
        return null
      }
      return { ...item, ...range, startMinutes, endMinutes }
    })
    .filter(Boolean)
    .sort((a, b) => a.startMinutes - b.startMinutes || a.endMinutes - b.endMinutes)

  const lanes = []
  for (const item of candidates) {
    let laneIndex = 0
    while (laneIndex < lanes.length && item.startMinutes < lanes[laneIndex]) {
      laneIndex += 1
    }
    lanes[laneIndex] = item.endMinutes
    item.laneIndex = laneIndex
  }

  const laneCount = Math.max(1, lanes.length)
  return candidates.map((item) => ({
    ...item,
    top: ((item.startMinutes - visibleStartMinutes) / 60) * 56,
    height: Math.max(28, ((item.endMinutes - item.startMinutes) / 60) * 56),
    width: `calc(${100 / laneCount}% - 6px)`,
    left: `calc(${(100 / laneCount) * item.laneIndex}% + 3px)`,
  }))
}

function getTimelineItemStyle(item) {
  const base = getTaskMarkerStyle(item)
  if (item.kind === 'suggestion') {
    return {
      '--list-accent': '#c9853f',
      '--list-bg': '#fff8ef',
      '--list-border': '#e6bf7f',
      '--list-strong': '#5f4208',
      '--list-soft': '#8a6a2e',
      ...base,
    }
  }
  const accent = base['--marker-accent'] || '#3650cf'
  return {
    '--list-accent': accent,
    '--list-bg': '#ffffff',
    '--list-border': hexToRgba(accent, 0.32),
    '--list-strong': '#223046',
    '--list-soft': '#5c6880',
    ...base,
  }
}

function startTimelineDrag(item, event, mode = 'move') {
  if (item.kind !== 'task' || actionLoading.value) {
    return
  }
  if (event.button !== 0) {
    return
  }
  timelineDrag.active = false
  timelineDrag.hasMoved = false
  timelineDrag.mode = mode
  timelineDrag.pointerId = event.pointerId
  timelineDrag.itemKey = item.key
  timelineDrag.taskId = item.task?.id || item.id
  timelineDrag.startY = event.clientY
  timelineDrag.startX = event.clientX
  timelineDrag.startTop = item.top
  timelineDrag.top = item.top
  timelineDrag.height = item.height
  timelineDrag.currentHeight = item.height
  timelineDrag.width = item.width
  timelineDrag.left = item.left
  timelineDrag.minuteOffset = 0
  timelineDrag.edgeMinuteOffset = 0
}

function handleTimelinePointerMove(event) {
  if ((!timelineDrag.itemKey && !timelineDrag.active) || event.pointerId !== timelineDrag.pointerId) {
    return
  }
  if (!timelineDrag.active) {
    const deltaY = Math.abs(event.clientY - timelineDrag.startY)
    const deltaX = Math.abs(event.clientX - timelineDrag.startX)
    if (Math.max(deltaY, deltaX) < 4) {
      return
    }
    timelineDrag.active = true
    timelineDrag.hasMoved = true
  }

  const pixelsPerMinute = getCalendarPixelsPerMinute()
  const snapPx = pixelsPerMinute * getCalendarSnapMinutes()
  const minHeight = getTimelineMinimumHeight()
  const dayHeight = (timelineEndHour - timelineStartHour) * 56

  if (timelineDrag.mode === 'resize-start') {
    const maxTop = (timelineDrag.startTop + timelineDrag.height) - minHeight
    const rawTop = timelineDrag.startTop + (event.clientY - timelineDrag.startY)
    const snappedTop = Math.round(rawTop / snapPx) * snapPx
    const clampedTop = Math.max(0, Math.min(maxTop, snappedTop))
    timelineDrag.top = clampedTop
    timelineDrag.currentHeight = (timelineDrag.startTop + timelineDrag.height) - clampedTop
    timelineDrag.minuteOffset = Math.round((clampedTop - timelineDrag.startTop) / pixelsPerMinute)
    timelineDrag.edgeMinuteOffset = 0
    return
  }

  if (timelineDrag.mode === 'resize-end') {
    const maxHeight = dayHeight - timelineDrag.startTop
    const rawHeight = timelineDrag.height + (event.clientY - timelineDrag.startY)
    const snappedHeight = Math.round(rawHeight / snapPx) * snapPx
    const clampedHeight = Math.max(minHeight, Math.min(maxHeight, snappedHeight))
    timelineDrag.top = timelineDrag.startTop
    timelineDrag.currentHeight = clampedHeight
    timelineDrag.minuteOffset = 0
    timelineDrag.edgeMinuteOffset = Math.round((clampedHeight - timelineDrag.height) / pixelsPerMinute)
    return
  }

  const maxTop = dayHeight - timelineDrag.height
  const rawTop = timelineDrag.startTop + (event.clientY - timelineDrag.startY)
  const snappedTop = Math.round(rawTop / snapPx) * snapPx
  const clampedTop = Math.max(0, Math.min(maxTop, snappedTop))
  timelineDrag.top = clampedTop
  timelineDrag.currentHeight = timelineDrag.height
  timelineDrag.minuteOffset = Math.round((clampedTop - timelineDrag.startTop) / pixelsPerMinute)
  timelineDrag.edgeMinuteOffset = 0
}

async function finishTimelineDrag(event) {
  if ((!timelineDrag.itemKey && !timelineDrag.active) || event.pointerId !== timelineDrag.pointerId) {
    return
  }
  if (!timelineDrag.active) {
    resetTimelineDrag()
    return
  }
  const task = pendingTasks.value.find((item) => String(item.id) === String(timelineDrag.taskId))
  const top = timelineDrag.top
  const height = timelineDrag.currentHeight
  const dragMode = timelineDrag.mode
  const changed = timelineDrag.hasMoved && (
    Math.abs(top - timelineDrag.startTop) >= 4
    || Math.abs(height - timelineDrag.height) >= 4
  )
  resetTimelineDrag()
  timelineDrag.suppressClickUntil = Date.now() + 220
  if (!task || !changed) {
    return
  }
  if (dragMode === 'resize-start' || dragMode === 'resize-end') {
    await updateTaskSchedule(
      task.id,
      buildSchedulePayloadForRange(top, height),
      '任务时间已调整',
    )
    return
  }
  await updateTaskSchedule(
    task.id,
    buildSchedulePayloadForTop(task, top),
    '任务时间已调整',
  )
}

function resetTimelineDrag() {
  timelineDrag.active = false
  timelineDrag.pointerId = null
  timelineDrag.itemKey = ''
  timelineDrag.taskId = null
  timelineDrag.hasMoved = false
  timelineDrag.mode = 'move'
  timelineDrag.startY = 0
  timelineDrag.startX = 0
  timelineDrag.startTop = 0
  timelineDrag.top = 0
  timelineDrag.height = 0
  timelineDrag.currentHeight = 0
  timelineDrag.width = '100%'
  timelineDrag.left = '0px'
  timelineDrag.minuteOffset = 0
  timelineDrag.edgeMinuteOffset = 0
}

function handleTimelineItemClick(item) {
  if (Date.now() < timelineDrag.suppressClickUntil) {
    return
  }
  openTaskPreview(item.task || item)
}

function openTaskPreview(task) {
  if (!task) {
    return
  }
  previewTask.value = task
  previewForm.title = String(task.title || '')
  previewForm.list_id = String(task.list_id || '')
  previewForm.priority = String(task.priority || 'medium')
  previewForm.weekly_goal_id = task.weekly_goal_id ? String(task.weekly_goal_id) : ''
  previewForm.start_at = toDateTimeLocalInputValue(task.start_at)
  previewForm.due_date = toDateTimeLocalInputValue(task.due_date)
  previewForm.estimated_duration_minutes = String(task.estimated_duration_minutes || '')
  previewForm.status = String(task.status || (task.completed_at ? 'completed' : 'pending'))
  previewForm.description = String(task.description || '')
  previewForm.tags_text = Array.isArray(task.tags) ? task.tags.join(' ') : ''
  previewOpenPanel.value = ''
}

function togglePreviewPanel(panel) {
  previewOpenPanel.value = previewOpenPanel.value === panel ? '' : panel
}

function closeTaskPreview() {
  previewTask.value = null
}

async function savePreviewTask() {
  if (!previewTask.value) {
    return
  }
  actionLoading.value = true
  message.value = ''
  error.value = ''
  try {
    const previousStatus = previewTask.value.status || (previewTask.value.completed_at ? 'completed' : 'not_started')
    const nextStatus = previewForm.status === 'completed' ? 'completed' : previewForm.status
    const payload = {
      title: previewForm.title || previewTask.value.title,
      list_id: previewForm.list_id ? Number(previewForm.list_id) : previewTask.value.list_id,
      priority: previewForm.priority || previewTask.value.priority || 'medium',
      weekly_goal_id: previewForm.weekly_goal_id ? Number(previewForm.weekly_goal_id) : null,
      start_at: previewForm.start_at || null,
      due_date: previewForm.due_date || null,
      estimated_duration_minutes: previewForm.estimated_duration_minutes
        ? Number(previewForm.estimated_duration_minutes)
        : null,
      description: previewForm.description || null,
      tags: normalizeTagText(previewForm.tags_text),
    }
    await request(`/api/tasks/${previewTask.value.id}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    })
    if (nextStatus === 'completed' && previousStatus !== 'completed') {
      await request(`/api/tasks/${previewTask.value.id}/complete`, {
        method: 'POST',
        body: JSON.stringify({}),
      })
    } else if (nextStatus !== 'completed' && previousStatus === 'completed') {
      await request(`/api/tasks/${previewTask.value.id}/reopen`, {
        method: 'POST',
        body: JSON.stringify({ due_date: payload.due_date }),
      })
    }
    message.value = '任务详情已更新'
    await loadTodayOverview()
    emit('tasks-changed')
    const updatedTask = pendingTasks.value.find((item) => String(item.id) === String(previewTask.value?.id))
      || completedTasks.value.find((item) => String(item.id) === String(previewTask.value?.id))
    previewTask.value = updatedTask || {
      ...previewTask.value,
      ...payload,
      status: nextStatus,
    }
  } catch (requestError) {
    error.value = requestError.message
  } finally {
    actionLoading.value = false
  }
}

function startListTaskDrag(task, event) {
  listDrag.active = true
  listDrag.taskId = task.id
  event.dataTransfer.effectAllowed = 'move'
  event.dataTransfer.setData('text/plain', String(task.id))
}

function endListTaskDrag() {
  listDrag.active = false
  listDrag.taskId = null
}

function onTimelineDragOver(event) {
  if (!listDrag.active) {
    return
  }
  event.preventDefault()
  event.dataTransfer.dropEffect = 'move'
}

async function onTimelineDrop(event) {
  if (!listDrag.active) {
    return
  }
  event.preventDefault()
  const task = pendingTasks.value.find((item) => String(item.id) === String(listDrag.taskId))
  const top = getTimelineTopFromPointer(event, event.currentTarget)
  endListTaskDrag()
  if (!task) {
    return
  }
  await updateTaskSchedule(
    task.id,
    buildSchedulePayloadForTop(task, top),
    '任务已安排到时间轴',
  )
}

const pendingTasks = computed(() => todayOverview.value?.pending_tasks || [])
const completedTasks = computed(() => todayOverview.value?.completed_tasks || [])
const pendingProposal = computed(() => todayOverview.value?.pending_proposal || null)
const visiblePendingProposal = computed(() => (
  pendingProposal.value?.status === 'pending' ? pendingProposal.value : null
))
const capacity = computed(() => todayOverview.value?.capacity || null)
const dailyRitual = computed(() => todayOverview.value?.daily_ritual || null)
const eveningRitual = computed(() => todayOverview.value?.evening_ritual || null)
const ritualRun = computed(() => dailyRitual.value?.run || null)
const eveningRitualRun = computed(() => eveningRitual.value?.run || null)
const ritualPromptPreference = computed(() => ({
  ...defaultRitualPromptWindow,
  ...(userPreference.value?.preference || {}),
}))
const isViewingToday = computed(() => selectedDate.value === formatDateKey(new Date(nowTimestamp.value)))
const currentClockMinutes = computed(() => {
  const now = new Date(nowTimestamp.value)
  return (now.getHours() * 60) + now.getMinutes()
})
const morningPromptInWindow = computed(() => {
  if (!isViewingToday.value) {
    return false
  }
  const start = parseClockMinutes(ritualPromptPreference.value.daily_ritual_prompt_start)
  const end = parseClockMinutes(ritualPromptPreference.value.daily_ritual_prompt_end)
  if (start <= end) {
    return currentClockMinutes.value >= start && currentClockMinutes.value <= end
  }
  return currentClockMinutes.value >= start || currentClockMinutes.value <= end
})
const eveningPromptInWindow = computed(() => {
  if (!isViewingToday.value) {
    return false
  }
  const start = parseClockMinutes(ritualPromptPreference.value.evening_ritual_prompt_start)
  const end = parseClockMinutes(ritualPromptPreference.value.evening_ritual_prompt_end)
  if (start <= end) {
    return currentClockMinutes.value >= start && currentClockMinutes.value <= end
  }
  return currentClockMinutes.value >= start || currentClockMinutes.value <= end
})
const morningRitualNeedsConfirm = computed(() => ritualRun.value?.status !== 'completed')
const eveningRitualNeedsConfirm = computed(() => eveningRitualRun.value?.status !== 'completed')
const showMorningButtonOnly = computed(() => morningRitualNeedsConfirm.value && !morningPromptInWindow.value)
const showEveningButtonOnly = computed(() => eveningRitualNeedsConfirm.value && !eveningPromptInWindow.value)
const shouldCollapseMorningRitual = computed(() => ritualRun.value?.status === 'completed')
const shouldCollapseEveningRitual = computed(() => eveningRitualRun.value?.status === 'completed')
const ritualTop3Ids = computed(() => new Set((dailyRitual.value?.top3_tasks || []).map((item) => String(item.id))))
const ritualCommittedIds = computed(() => new Set((dailyRitual.value?.committed_tasks || []).map((item) => String(item.id))))
const ritualCandidateTasks = computed(() => dailyRitual.value?.candidate_tasks || [])
const ritualCarryoverTasks = computed(() => dailyRitual.value?.carryover_tasks || [])
const ritualDrift = computed(() => dailyRitual.value?.drift || null)
const visibleRitualDrift = computed(() => (
  ritualDrift.value?.card_visible ? ritualDrift.value : null
))
const ritualDriftSnapshot = computed(() => visibleRitualDrift.value?.snapshot || {})
const ritualDriftSuggestions = computed(() => visibleRitualDrift.value?.suggestions || [])
const eveningCompletionOverview = computed(() => eveningRitual.value?.completion_overview || {})
const eveningUnfinishedTasks = computed(() => eveningRitual.value?.unfinished_tasks || [])
const eveningCompletedTasks = computed(() => eveningRitual.value?.completed_tasks || [])
const tomorrowCandidateTasks = computed(() => eveningRitual.value?.tomorrow_candidate_tasks || [])
const tomorrowTop3SeedTasks = computed(() => eveningRitual.value?.tomorrow_top3_seed_tasks || [])

const suggestionMapByTaskId = computed(() => {
  const result = new Map()
  for (const suggestion of visiblePendingProposal.value?.today_suggestions || []) {
    if (suggestion.task_id) {
      result.set(String(suggestion.task_id), suggestion)
    }
  }
  return result
})

const toolbarStats = computed(() => {
  const summary = todayOverview.value?.summary || {}
  const capacityPayload = todayOverview.value?.capacity || {}
  return [
    `待做 ${summary.pending_task_count || 0}`,
    `完成 ${summary.completed_task_count || 0}`,
    `延续 ${summary.carryover_task_count || 0}`,
    `剩余 ${formatDuration(capacityPayload.remaining_minutes || 0)}`,
  ]
})

const ritualSelectionSummary = computed(() => {
  const candidateMap = new Map(ritualCandidateTasks.value.map((item) => [Number(item.id), item]))
  const top3Tasks = ritualForm.top3TaskIds
    .map((item) => candidateMap.get(Number(item)) || pendingTasks.value.find((task) => Number(task.id) === Number(item)))
    .filter(Boolean)
  const committedTasks = ritualForm.committedTaskIds
    .map((item) => candidateMap.get(Number(item)) || pendingTasks.value.find((task) => Number(task.id) === Number(item)))
    .filter(Boolean)
  const totalMinutes = committedTasks.reduce((sum, item) => sum + Number(item.estimated_duration_minutes || 0), 0)
  return {
    top3Tasks,
    committedTasks,
    totalMinutes,
  }
})

const eveningSelectionSummary = computed(() => {
  const candidateMap = new Map(tomorrowCandidateTasks.value.map((item) => [Number(item.id), item]))
  const tomorrowSeedTasks = ritualForm.tomorrowTop3SeedTaskIds
    .map((item) => candidateMap.get(Number(item)) || pendingTasks.value.find((task) => Number(task.id) === Number(item)))
    .filter(Boolean)
  const tomorrowCommittedTasks = ritualForm.tomorrowCandidateTaskIds
    .map((item) => candidateMap.get(Number(item)) || pendingTasks.value.find((task) => Number(task.id) === Number(item)))
    .filter(Boolean)
  const totalMinutes = tomorrowCommittedTasks.reduce((sum, item) => sum + Number(item.estimated_duration_minutes || 0), 0)
  return {
    tomorrowSeedTasks,
    tomorrowCommittedTasks,
    totalMinutes,
  }
})

const previewMetaSummary = computed(() => {
  if (!previewTask.value) {
    return []
  }
  const items = []
  if (previewForm.start_at || previewForm.due_date) {
    items.push(`时间 ${formatWallClockRange(previewForm.start_at, previewForm.due_date)}`)
  }
  if (previewForm.estimated_duration_minutes) {
    items.push(`时长 ${formatDuration(previewForm.estimated_duration_minutes)}`)
  }
  if (previewForm.weekly_goal_id) {
    const goal = props.weeklyGoals.find((item) => String(item.id) === String(previewForm.weekly_goal_id))
    if (goal?.title) {
      items.push(`周目标 ${goal.title}`)
    }
  }
  if (previewForm.status) {
    items.push(`状态 ${getStatusLabel(previewForm.status)}`)
  }
  if (previewForm.priority) {
    items.push(`优先级 ${getPriorityLabel(previewForm.priority)}`)
  }
  if (previewForm.tags_text.trim()) {
    items.push(`标签 ${normalizeTagText(previewForm.tags_text).join(' ')}`)
  }
  return items
})

const timelineSlots = computed(() => {
  return Array.from({ length: timelineEndHour - timelineStartHour }, (_, index) => {
    const hour = timelineStartHour + index
    return {
      key: `slot-${hour}`,
      label: `${String(hour).padStart(2, '0')}:00`,
    }
  })
})

const timelineItems = computed(() => {
  const items = []
  for (const task of pendingTasks.value) {
    if (!task.start_at && !task.due_date) {
      continue
    }
    items.push({
      key: `task-${task.id}`,
      kind: 'task',
      id: task.id,
      task,
      title: task.title,
      list_id: task.list_id,
      start_at: task.start_at,
      due_date: task.due_date,
      estimated_duration_minutes: task.estimated_duration_minutes,
      list_name: task.list_name,
      is_overdue_carryover: task.is_overdue_carryover,
      has_suggestion: suggestionMapByTaskId.value.has(String(task.id)),
    })
  }
  for (const suggestion of visiblePendingProposal.value?.today_suggestions || []) {
    items.push({
      key: `suggestion-${suggestion.id}`,
      kind: 'suggestion',
      id: suggestion.id,
      task: suggestion.task,
      title: suggestion.task_title,
      list_id: suggestion.task?.list_id,
      start_at: suggestion.proposed_start_at,
      due_date: suggestion.proposed_due_date,
      estimated_duration_minutes: suggestion.task?.estimated_duration_minutes,
      list_name: suggestion.list_name,
      reasoning: suggestion.reasoning,
    })
  }
  return buildTimeAxisTaskLayouts(items, selectedDate.value).map((item) => {
    if (timelineDrag.active && item.key === timelineDrag.itemKey && item.kind === 'task') {
      return {
        ...item,
        top: timelineDrag.top,
        height: timelineDrag.currentHeight,
        isDragging: true,
      }
    }
    return {
      ...item,
      isDragging: false,
    }
  })
})

function maybeAutoOpenRitualModal() {
  if (ritualOpen.value || actionLoading.value || !isViewingToday.value) {
    return
  }
  if (dailyRitual.value && morningRitualNeedsConfirm.value && morningPromptInWindow.value) {
    if (autoPromptShown.morning !== selectedDate.value) {
      autoPromptShown.morning = selectedDate.value
      openRitualModal('morning')
    }
    return
  }
  if (eveningRitual.value && eveningRitualNeedsConfirm.value && eveningPromptInWindow.value) {
    if (autoPromptShown.evening !== selectedDate.value) {
      autoPromptShown.evening = selectedDate.value
      openRitualModal('evening')
    }
  }
}

watch(selectedDate, () => {
  loadTodayOverview()
})

watch(
  () => [selectedDate.value, ritualRun.value?.status || '', eveningRitualRun.value?.status || ''].join('|'),
  () => {
    ritualCardVisibility.morning = !shouldCollapseMorningRitual.value
    ritualCardVisibility.evening = !shouldCollapseEveningRitual.value
  },
  { immediate: true },
)

watch(
  () => props.allTasks.map((item) => `${item.id}:${item.status}:${item.updated_at}:${item.start_at}:${item.due_date}`).join('|'),
  () => {
    loadTodayOverview()
  },
)

watch(
  () => [
    selectedDate.value,
    morningPromptInWindow.value,
    eveningPromptInWindow.value,
    ritualRun.value?.status || '',
    eveningRitualRun.value?.status || '',
  ].join('|'),
  () => {
    maybeAutoOpenRitualModal()
  },
)

onMounted(() => {
  loadTodayOverview()
  loadUserPreference()
  nowTicker = window.setInterval(() => {
    nowTimestamp.value = Date.now()
  }, 60000)
  window.addEventListener('pointermove', handleTimelinePointerMove)
  window.addEventListener('pointerup', finishTimelineDrag)
  window.addEventListener('pointercancel', finishTimelineDrag)
})

onBeforeUnmount(() => {
  if (nowTicker) {
    window.clearInterval(nowTicker)
    nowTicker = null
  }
  window.removeEventListener('pointermove', handleTimelinePointerMove)
  window.removeEventListener('pointerup', finishTimelineDrag)
  window.removeEventListener('pointercancel', finishTimelineDrag)
})
</script>

<template>
  <main class="today-workspace">
    <AppRail
      rail-class="today-rail"
      current-page="today"
      @navigate-home="emit('navigate-home')"
      @open-today="loadTodayOverview"
      @open-planning="emit('open-planning', visiblePendingProposal?.id || '')"
      @open-settings="emit('open-settings')"
      @logout="emit('logout')"
    />

    <AppMobileTopbar
      current-page="today"
      title="Today"
      subtitle="执行视图"
      leading-label="任务"
      leading-icon="home-color"
      @leading-click="emit('navigate-home')"
      @navigate-home="emit('navigate-home')"
      @open-today="loadTodayOverview"
      @open-planning="emit('open-planning', visiblePendingProposal?.id || '')"
      @open-settings="emit('open-settings')"
      @logout="emit('logout')"
    />

    <section class="today-content">
      <header class="today-toolbar">
        <div class="today-toolbar-main">
          <strong>{{ formatDateLabel(todayOverview?.date || selectedDate) }}</strong>
          <span v-for="item in toolbarStats" :key="item" class="today-toolbar-chip">{{ item }}</span>
        </div>
        <div class="today-toolbar-actions">
          <button type="button" class="ghost-button compact" @click="shiftDate(-1)">‹</button>
          <button type="button" class="ghost-button compact" @click="selectedDate = formatDateKey(new Date())">今天</button>
          <button type="button" class="ghost-button compact" @click="shiftDate(1)">›</button>
        </div>
      </header>

      <section v-if="capacity" class="capacity-card" :class="{ overload: capacity.has_overload }">
        <div class="capacity-card-head">
          <div class="capacity-title-row">
            <p class="board-caption">今日容量</p>
            <div v-if="capacity.date" class="capacity-date-nav">
              <button type="button" class="capacity-nav-button" @click="shiftDate(-1)">‹</button>
              <span class="capacity-date-label">{{ formatDateLabel(capacity.date) }}</span>
              <button type="button" class="capacity-nav-button" @click="shiftDate(1)">›</button>
            </div>
          </div>
          <div class="capacity-metric-row">
            <span>总 {{ formatDuration(capacity.total_capacity_minutes) }}</span>
            <span>占用 {{ formatDuration(capacity.occupied_minutes) }}</span>
            <span>剩余 {{ formatDuration(capacity.remaining_minutes) }}</span>
          </div>
        </div>
        <div class="planning-bar-track compact">
          <div
            class="planning-bar-fill"
            :class="{ overload: capacity.has_overload }"
            :style="getCapacityBarStyle(capacity.occupied_minutes, capacity.usage_ratio)"
          ></div>
          <button
            v-for="marker in getDailyCapacityMarkers(capacity, pendingTasks)"
            :key="marker.key"
            type="button"
            class="capacity-task-marker capacity-task-marker-main"
            :style="{ left: `${marker.left}%`, ...getTaskMarkerStyle(marker.task) }"
            :title="`${getTaskIdLabel(marker.task)} ${marker.task.title}`"
            @click.stop="toggleCapacityMarker(marker.key)"
          >
            <span class="capacity-task-marker-pin"></span>
            <span
              v-if="isCapacityMarkerOpen(marker.key)"
              class="capacity-task-popover"
            >
              <strong>{{ getTaskIdLabel(marker.task) }} {{ marker.task.title }}</strong>
              <small v-if="formatTaskTimeRange(marker.task)">{{ formatTaskTimeRange(marker.task) }}</small>
              <small v-if="formatDuration(marker.task.estimated_duration_minutes)">{{ formatDuration(marker.task.estimated_duration_minutes) }}</small>
            </span>
          </button>
        </div>
        <div class="capacity-window-list">
          <span
            v-for="segment in getCapacitySegments(capacity)"
            :key="`${segment.kind}-${segment.start}-${segment.end}`"
            class="capacity-window"
            :class="segment.kind"
            :style="{ flexGrow: Math.max(1, segment.duration_minutes || 1) }"
          >
            <span class="capacity-window-head">
              <strong>{{ segment.label }}</strong>
              <em>{{ segment.start }} - {{ segment.end }}</em>
              <span>{{ formatDuration(segment.occupied_minutes) }}</span>
            </span>
            <span class="capacity-window-track">
              <span
                class="capacity-window-fill"
                :class="{ overload: segment.has_overload }"
                :style="getCapacityBarStyle(segment.occupied_minutes, segment.usage_ratio, 8)"
              ></span>
            </span>
          </span>
        </div>
      </section>

      <p v-if="message" class="today-feedback success">{{ message }}</p>
      <p v-if="error" class="today-feedback error">{{ error }}</p>

      <section v-if="visibleRitualDrift" class="drift-alert-card" :class="ritualDriftSnapshot.drift_level || 'none'">
        <div class="drift-alert-copy">
          <p class="board-caption">偏航提醒</p>
          <strong>{{ getDriftLevelLabel(ritualDriftSnapshot.drift_level) }}</strong>
          <div class="ritual-chip-row">
            <span
              v-for="driftType in (ritualDriftSnapshot.drift_types || [])"
              :key="`drift-type-${driftType}`"
              class="ritual-chip strong"
            >
              {{ getDriftTypeLabel(driftType) }}
            </span>
            <span class="ritual-chip">容量剩余 {{ formatDuration(ritualDriftSnapshot.remaining_capacity_minutes || 0) }}</span>
            <span class="ritual-chip">已选工作量 {{ formatDuration(ritualDriftSnapshot.selected_work_minutes || 0) }}</span>
            <span class="ritual-chip">Top 3 进度 {{ ritualDriftSnapshot.top3_progress_count || 0 }}/{{ ritualDriftSnapshot.top3_total_count || 0 }}</span>
          </div>
          <div v-if="ritualDriftSuggestions.length" class="drift-suggestion-list">
            <article
              v-for="(suggestion, index) in ritualDriftSuggestions"
              :key="`drift-suggestion-${index}`"
              class="drift-suggestion-item"
            >
              <strong>{{ getRescheduleSuggestionLabel(suggestion.type) }}</strong>
              <p>{{ suggestion.reason }}</p>
              <small>{{ suggestion.suggested_action }}</small>
            </article>
          </div>
        </div>
        <div class="drift-alert-actions">
          <button type="button" class="primary-button compact" :disabled="actionLoading" @click="openRitualModal('morning')">
            查看建议
          </button>
          <button type="button" class="ghost-button compact" :disabled="actionLoading" @click="completeDriftCard">
            标记已处理
          </button>
        </div>
      </section>

      <section v-if="dailyRitual || eveningRitual" class="ritual-collapsed-toolbar">
        <button
          v-if="dailyRitual && ((shouldCollapseMorningRitual && !ritualCardVisibility.morning) || showMorningButtonOnly)"
          type="button"
          class="ritual-collapsed-button"
          :class="{ attention: showMorningButtonOnly && morningRitualNeedsConfirm }"
          @click="showMorningButtonOnly ? openRitualModal('morning') : openCollapsedRitual('morning')"
        >
          {{ showMorningButtonOnly && morningRitualNeedsConfirm ? '今日计划待确认' : '今日计划' }}
        </button>
        <button
          v-if="eveningRitual && ((shouldCollapseEveningRitual && !ritualCardVisibility.evening) || showEveningButtonOnly)"
          type="button"
          class="ritual-collapsed-button"
          :class="{ attention: showEveningButtonOnly && eveningRitualNeedsConfirm }"
          @click="showEveningButtonOnly ? openRitualModal('evening') : openCollapsedRitual('evening')"
        >
          {{ showEveningButtonOnly && eveningRitualNeedsConfirm ? '晚间收尾待确认' : '晚间收尾' }}
        </button>
      </section>

      <section v-if="dailyRitual && ritualCardVisibility.morning && !showMorningButtonOnly" class="ritual-summary-card" :class="{ completed: ritualRun?.status === 'completed' }">
        <div class="ritual-summary-copy">
          <p class="board-caption">Daily Ritual</p>
          <strong v-if="ritualRun?.status === 'completed'">{{ ritualRun?.summary || '今日计划已确认' }}</strong>
          <strong v-else-if="ritualRun?.status === 'draft'">今日计划已保存为草稿，继续补完 Top 3 和承诺项。</strong>
          <strong v-else>开始一次晨间规划，先处理昨日遗留，再确认今天的 Top 3。</strong>
          <div v-if="(dailyRitual.top3_tasks || []).length" class="ritual-chip-row">
            <span v-for="task in dailyRitual.top3_tasks" :key="`ritual-top3-${task.id}`" class="ritual-chip strong">
              Top 3 · {{ task.title }}
            </span>
          </div>
          <div v-else class="ritual-chip-row">
            <span class="ritual-chip">延续 {{ ritualCarryoverTasks.length }}</span>
            <span class="ritual-chip">候选 {{ ritualCandidateTasks.length }}</span>
            <span class="ritual-chip">剩余 {{ formatDuration(dailyRitual.capacity?.remaining_minutes || 0) }}</span>
          </div>
        </div>
        <div class="ritual-summary-actions">
          <button
            v-if="shouldCollapseMorningRitual"
            type="button"
            class="ghost-button compact"
            :disabled="actionLoading"
            @click="collapseRitualCard('morning')"
          >
            收起
          </button>
          <button type="button" class="primary-button compact" :disabled="actionLoading" @click="openRitualModal('morning')">
            {{ ritualRun?.status === 'completed' ? '编辑今日计划' : (ritualRun?.status === 'draft' ? '继续规划' : '开始今日计划') }}
          </button>
        </div>
      </section>

      <section v-if="eveningRitual && ritualCardVisibility.evening && !showEveningButtonOnly" class="ritual-summary-card evening" :class="{ completed: eveningRitualRun?.status === 'completed' }">
        <div class="ritual-summary-copy">
          <p class="board-caption">Evening Shutdown</p>
          <strong v-if="eveningRitualRun?.status === 'completed'">{{ eveningRitualRun?.summary || '今日收尾已完成' }}</strong>
          <strong v-else-if="eveningRitualRun?.status === 'draft'">晚间收尾已保存为草稿，继续补完遗留处理与明日预排。</strong>
          <strong v-else>晚间回看今日承诺，处理遗留任务，并给明天准备候选清单。</strong>
          <div class="ritual-chip-row">
            <span class="ritual-chip strong">Top 3 完成 {{ eveningCompletionOverview.top3_completed_count || 0 }}/{{ eveningCompletionOverview.top3_total_count || 0 }}</span>
            <span class="ritual-chip">承诺项 {{ eveningCompletionOverview.committed_completed_count || 0 }}/{{ eveningCompletionOverview.committed_total_count || 0 }}</span>
            <span class="ritual-chip">遗留 {{ eveningUnfinishedTasks.length }}</span>
            <span class="ritual-chip">明日候选 {{ tomorrowCandidateTasks.length }}</span>
          </div>
        </div>
        <div class="ritual-summary-actions">
          <button
            v-if="shouldCollapseEveningRitual"
            type="button"
            class="ghost-button compact"
            :disabled="actionLoading"
            @click="collapseRitualCard('evening')"
          >
            收起
          </button>
          <button type="button" class="primary-button compact" :disabled="actionLoading" @click="openRitualModal('evening')">
            {{ eveningRitualRun?.status === 'completed' ? '编辑晚间收尾' : (eveningRitualRun?.status === 'draft' ? '继续收尾' : '开始晚间收尾') }}
          </button>
        </div>
      </section>

      <section v-if="visiblePendingProposal" class="today-proposal-strip">
        <div class="today-proposal-copy">
          <strong>{{ visiblePendingProposal.title }}</strong>
          <span>{{ visiblePendingProposal.pending_suggestion_count }} 条建议待确认</span>
          <small>{{ visiblePendingProposal.summary || 'AI 规划已进入今天时间轴，可直接审核。' }}</small>
        </div>
        <div class="today-proposal-actions">
          <button type="button" class="primary-button compact" :disabled="actionLoading" @click="respondProposal('accept')">接受预案</button>
          <button type="button" class="ghost-button compact" :disabled="actionLoading" @click="respondProposal('reject')">拒绝</button>
          <button type="button" class="ghost-button compact" @click="emit('open-planning', visiblePendingProposal.id)">规划页</button>
        </div>
      </section>

      <section class="today-layout">
        <div class="today-list-column">
          <section class="today-list-panel">
            <div class="group-head">
              <h3>今日任务</h3>
              <span>{{ pendingTasks.length }}</span>
            </div>
            <div v-if="loading" class="today-empty-state">正在加载 Today 视图...</div>
            <div v-else-if="!pendingTasks.length" class="today-empty-state">今天没有待做任务。</div>
            <div v-else class="tick-list">
              <article
                v-for="task in pendingTasks"
                :key="task.id"
                class="tick-row today-tick-row"
                :class="{ dragging: listDrag.active && String(listDrag.taskId) === String(task.id) }"
                :style="getTimelineItemStyle({ task, list_id: task.list_id })"
                draggable="true"
                @dragstart="startListTaskDrag(task, $event)"
                @dragend="endListTaskDrag"
              >
                <button
                  type="button"
                  class="check-circle"
                  :disabled="actionLoading"
                  @click.stop="completeTask(task)"
                ></button>
                <div class="tick-main" @click="openTaskPreview(task)">
                  <strong><span class="task-id-inline">{{ getTaskIdLabel(task) }}</span>{{ task.title }}</strong>
                  <p>{{ task.description || task.list_name || '未填写描述' }}</p>
                </div>
                <div class="tick-meta">
                  <span v-if="task.is_overdue_carryover" class="meta-badge today-badge danger">延续事项</span>
                  <span v-if="ritualTop3Ids.has(String(task.id))" class="meta-badge today-badge top3">Top 3</span>
                  <span v-else-if="ritualCommittedIds.has(String(task.id))" class="meta-badge today-badge committed">承诺项</span>
                  <span v-if="suggestionMapByTaskId.has(String(task.id))" class="meta-badge today-badge ai">AI 建议</span>
                  <span v-if="formatTaskTimeRange(task)" class="meta-badge">🕒 {{ formatTaskTimeRange(task) }}</span>
                  <span v-if="formatDuration(task.estimated_duration_minutes)" class="meta-badge">⏳ {{ formatDuration(task.estimated_duration_minutes) }}</span>
                  <button type="button" class="ghost-button compact" :disabled="actionLoading" @click.stop="postponeTask(task)">顺延</button>
                </div>
              </article>
            </div>
          </section>

          <section v-if="completedTasks.length" class="today-list-panel compact">
            <div class="group-head">
              <h3>已完成</h3>
              <span>{{ completedTasks.length }}</span>
            </div>
            <div class="tick-list">
              <article
                v-for="task in completedTasks"
                :key="task.id"
                class="tick-row today-tick-row done"
                :style="getTimelineItemStyle({ task, list_id: task.list_id })"
              >
                <button type="button" class="check-circle checked"></button>
                <div class="tick-main" @click="openTaskPreview(task)">
                  <strong><span class="task-id-inline">{{ getTaskIdLabel(task) }}</span>{{ task.title }}</strong>
                  <p>{{ task.list_name || '已完成任务' }}</p>
                </div>
                <div class="tick-meta">
                  <span v-if="formatDateTimeShort(task.completed_at)" class="meta-badge">✓ {{ formatDateTimeShort(task.completed_at) }}</span>
                </div>
              </article>
            </div>
          </section>
        </div>

        <div class="today-timeline-panel">
          <div class="group-head">
            <h3>时间轴</h3>
            <span>{{ timelineItems.length }} 个时间块</span>
          </div>
          <div class="today-timeline-shell">
            <div class="today-timeline-main">
              <div class="today-axis-grid" :class="{ 'drop-active': listDrag.active }" @dragover="onTimelineDragOver" @drop="onTimelineDrop">
                <div v-for="slot in timelineSlots" :key="slot.key" class="time-axis-grid-line"></div>
                <div
                  v-if="timelineDrag.active"
                  class="time-axis-snap-line"
                  :style="{ top: `${timelineDrag.top}px` }"
                >
                  <span>{{ formatDateTimeShort(topToDateTimeText(timelineDrag.top)) }}</span>
                </div>
                <article
                  v-for="item in timelineItems"
                  :key="item.key"
                  class="time-axis-task density-full today-axis-task"
                  :class="{ suggestion: item.kind === 'suggestion', dragging: item.isDragging }"
                  :style="{
                    ...getTimelineItemStyle(item),
                    top: `${item.top}px`,
                    height: `${item.height}px`,
                    left: item.left,
                    width: item.width,
                  }"
                  @pointerdown.stop.prevent="startTimelineDrag(item, $event)"
                  @click="handleTimelineItemClick(item)"
                >
                  <span
                    v-if="item.kind === 'task'"
                    class="time-axis-task-handle top"
                    @pointerdown.stop.prevent="startTimelineDrag(item, $event, 'resize-start')"
                  ></span>
                  <span class="time-axis-task-title">{{ item.title }}</span>
                  <small>{{ formatDateTimeShort(item.start_at) }} - {{ formatDateTimeShort(item.due_date) }}</small>
                  <div class="time-axis-task-meta">
                    <span class="meta-list">{{ item.list_name || '未分组清单' }}</span>
                    <span v-if="item.kind === 'suggestion'" class="meta-ai-state">AI 建议</span>
                    <span v-else-if="item.is_overdue_carryover" class="meta-ai-state carryover">延续事项</span>
                  </div>
                  <p v-if="item.kind === 'suggestion' && item.reasoning" class="time-axis-task-desc">{{ item.reasoning }}</p>
                  <span
                    v-if="item.kind === 'task'"
                    class="time-axis-task-handle bottom"
                    @pointerdown.stop.prevent="startTimelineDrag(item, $event, 'resize-end')"
                  ></span>
                </article>
              </div>
            </div>
            <div class="today-time-axis-column">
              <div class="today-time-axis-head"></div>
              <div class="today-time-axis-slots">
                <div v-for="slot in timelineSlots" :key="slot.key" class="time-axis-slot">
                  <span>{{ slot.label }}</span>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>
    </section>

    <div v-if="previewTask" class="modal-mask" @click.self="closeTaskPreview">
      <div class="modal-panel quick-capture-modal today-task-preview">
        <div class="modal-head">
          <div class="today-preview-head">
            <p class="settings-panel-label">任务详情</p>
            <div class="today-preview-head-row">
              <div class="today-preview-head-inline">
                <h2>编辑 {{ getTaskIdLabel(previewTask) }} 任务</h2>
                <span
                  class="status-pill"
                  :class="`status-${getStatusTone(previewTask.status || 'not_started')}`"
                >
                  {{ getStatusIcon(previewTask.status || 'not_started') }} {{ getStatusLabel(previewTask.status || 'not_started') }}
                </span>
                <span v-if="previewTask.list_name" class="quick-capture-summary-chip">清单 {{ previewTask.list_name }}</span>
              </div>
              <div class="today-preview-head-actions">
                <button
                  v-if="previewTask.status !== 'completed'"
                  type="button"
                  class="status-chip today-preview-head-action"
                  :disabled="actionLoading"
                  @click="postponeTask(previewTask); closeTaskPreview()"
                >
                  ↗ 顺延
                </button>
                <button
                  v-if="previewTask.status !== 'completed'"
                  type="button"
                  class="status-chip active today-preview-head-action"
                  :disabled="actionLoading"
                  @click="completeTask(previewTask); closeTaskPreview()"
                >
                  ✓ 完成
                </button>
              </div>
            </div>
          </div>
        </div>
        <div class="modal-grid single-column-grid quick-capture-grid today-preview-shell">
          <section class="quick-capture-panel today-preview-card">
            <div class="quick-capture-core-grid today-preview-grid">
              <label class="field-block full">
                <span>标题</span>
                <input v-model="previewForm.title" type="text" placeholder="任务标题" />
              </label>
              <div class="field-block full today-preview-tool-block">
                <div class="composer-tools quick-capture-tools today-preview-tools" role="tablist" aria-label="任务元数据编辑">
                  <button
                    type="button"
                    class="tool-chip"
                    :class="{ active: previewOpenPanel === 'list' || previewForm.list_id }"
                    @click="togglePreviewPanel('list')"
                  >
                    <span>☰</span> 清单
                  </button>
                  <button
                    type="button"
                    class="tool-chip"
                    :class="{ active: previewOpenPanel === 'priority' || previewForm.priority }"
                    @click="togglePreviewPanel('priority')"
                  >
                    <span>⚑</span> 优先级
                  </button>
                  <button
                    type="button"
                    class="tool-chip"
                    :class="{ active: previewOpenPanel === 'schedule' || previewForm.start_at || previewForm.due_date }"
                    @click="togglePreviewPanel('schedule')"
                  >
                    <span>📅</span> 时间
                  </button>
                  <button
                    type="button"
                    class="tool-chip"
                    :class="{ active: previewOpenPanel === 'duration' || previewForm.estimated_duration_minutes }"
                    @click="togglePreviewPanel('duration')"
                  >
                    <span>⏳</span> 时长
                  </button>
                  <button
                    type="button"
                    class="tool-chip"
                    :class="{ active: previewOpenPanel === 'goal' || previewForm.weekly_goal_id }"
                    @click="togglePreviewPanel('goal')"
                  >
                    <span>◎</span> 周目标
                  </button>
                  <button
                    type="button"
                    class="tool-chip"
                    :class="{ active: previewOpenPanel === 'status' || previewForm.status }"
                    @click="togglePreviewPanel('status')"
                  >
                    <span>◔</span> 状态
                  </button>
                  <button
                    type="button"
                    class="tool-chip"
                    :class="{ active: previewOpenPanel === 'tags' || previewForm.tags_text }"
                    @click="togglePreviewPanel('tags')"
                  >
                    <span>#</span> 标签
                  </button>
                  <button
                    type="button"
                    class="tool-chip"
                    :class="{ active: previewOpenPanel === 'notes' || previewForm.description }"
                    @click="togglePreviewPanel('notes')"
                  >
                    <span>📝</span> 备注
                  </button>
                </div>
              </div>
            </div>
            <div v-if="previewMetaSummary.length" class="quick-capture-summary">
              <span
                v-for="item in previewMetaSummary"
                :key="`preview-summary-${item}`"
                class="quick-capture-summary-chip"
              >
                {{ item }}
              </span>
            </div>
          </section>

          <section v-if="previewOpenPanel" class="quick-capture-panel today-preview-card">
            <template v-if="previewOpenPanel === 'list'">
              <label class="field-block full">
                <span>清单</span>
                <select v-model="previewForm.list_id">
                  <option disabled value="">请选择清单</option>
                  <option v-for="list in lists" :key="`preview-list-${list.id}`" :value="String(list.id)">
                    {{ list.name }}
                  </option>
                </select>
              </label>
            </template>

            <template v-else-if="previewOpenPanel === 'priority'">
              <label class="field-block full">
                <span>优先级</span>
                <select
                  v-model="previewForm.priority"
                  class="priority-select"
                  :class="getPrioritySelectClass(previewForm.priority)"
                >
                  <option value="high">high</option>
                  <option value="medium">medium</option>
                  <option value="low">low</option>
                </select>
              </label>
            </template>

            <template v-else-if="previewOpenPanel === 'schedule'">
              <div class="schedule-row">
                <label class="mini-field schedule-mini-field">
                  <span>开始</span>
                  <input v-model="previewForm.start_at" type="datetime-local" />
                </label>
                <label class="mini-field schedule-mini-field">
                  <span>截止</span>
                  <input v-model="previewForm.due_date" type="datetime-local" />
                </label>
              </div>
            </template>

            <template v-else-if="previewOpenPanel === 'duration'">
              <div class="schedule-row">
                <label class="mini-field schedule-mini-field">
                  <span>预计时长</span>
                  <input v-model="previewForm.estimated_duration_minutes" type="number" min="5" step="5" placeholder="分钟" />
                </label>
              </div>
            </template>

            <template v-else-if="previewOpenPanel === 'goal'">
              <label class="field-block full">
                <span>周目标</span>
                <select v-model="previewForm.weekly_goal_id">
                  <option value="">暂不关联</option>
                  <option v-for="goal in weeklyGoals" :key="`today-goal-${goal.id}`" :value="String(goal.id)">
                    {{ goal.title }}
                  </option>
                </select>
              </label>
            </template>

            <template v-else-if="previewOpenPanel === 'status'">
              <label class="field-block full">
                <span>状态</span>
                <select v-model="previewForm.status">
                  <option value="pending">待处理</option>
                  <option value="not_started">未开始</option>
                  <option value="in_progress">进行中</option>
                  <option value="overdue">已逾期</option>
                  <option value="completed">已完成</option>
                </select>
              </label>
            </template>

            <template v-else-if="previewOpenPanel === 'tags'">
              <label class="field-block full">
                <span>标签</span>
                <input v-model="previewForm.tags_text" type="text" placeholder="#work #meeting 或 work, meeting" />
              </label>
            </template>

            <template v-else-if="previewOpenPanel === 'notes'">
              <label class="field-block full">
                <span>备注</span>
                <textarea v-model="previewForm.description" rows="3" placeholder="补充说明，可选"></textarea>
              </label>
            </template>
          </section>

          <section class="today-preview-footer">
            <div class="today-preview-footer-meta"></div>
            <div class="today-preview-footer-groups">
              <div class="today-preview-footer-actions today-preview-footer-actions-left"></div>
              <div class="today-preview-footer-actions today-preview-footer-actions-right">
                <button type="button" class="ghost-button compact" @click="closeTaskPreview">取消</button>
                <button
                  type="button"
                  class="ghost-button compact"
                  :disabled="actionLoading"
                  @click="savePreviewTask"
                >
                  保存修改
                </button>
              </div>
            </div>
          </section>
        </div>
      </div>
    </div>

    <div v-if="ritualOpen" class="modal-mask" @click.self="closeRitualModal">
      <div class="modal-panel daily-ritual-modal">
        <div class="modal-head">
          <div class="today-preview-head">
            <div class="today-preview-head-row">
              <div class="today-preview-head-inline">
                <p class="settings-panel-label">{{ ritualMode === 'evening' ? 'Evening Shutdown' : 'Daily Ritual' }}</p>
                <h2>{{ formatDateLabel(selectedDate) }} {{ ritualMode === 'evening' ? '晚间收尾' : '计划确认' }}</h2>
              </div>
              <div class="today-preview-head-actions">
                <button type="button" class="ghost-button compact" @click="closeRitualModal">关闭</button>
              </div>
            </div>
          </div>
        </div>

        <div v-if="ritualMode === 'morning'" class="daily-ritual-body">
          <section class="daily-ritual-block">
            <div class="group-head">
              <h3>Step 1 · 昨日遗留</h3>
              <span>{{ ritualCarryoverTasks.length }}</span>
            </div>
            <p class="daily-ritual-note">先决定昨日没收掉的事项今天怎么处理。</p>
            <div v-if="!ritualCarryoverTasks.length" class="today-empty-state">没有需要处理的遗留事项。</div>
            <div v-else class="daily-ritual-list">
              <article v-for="task in ritualCarryoverTasks" :key="`ritual-carry-${task.id}`" class="daily-ritual-item">
                <div class="daily-ritual-item-copy">
                  <strong>{{ getTaskIdLabel(task) }} {{ task.title }}</strong>
                  <p>{{ task.description || task.list_name || '未填写描述' }}</p>
                </div>
                <div class="daily-ritual-item-actions">
                  <button
                    type="button"
                    class="tool-chip"
                    :class="{ active: getCarryoverDecision(task.id).decision_type === 'carryover' }"
                    @click="updateCarryoverDecision(task.id, 'carryover')"
                  >
                    今天继续
                  </button>
                  <button
                    type="button"
                    class="tool-chip"
                    :class="{ active: getCarryoverDecision(task.id).decision_type === 'defer' }"
                    @click="updateCarryoverDecision(task.id, 'defer')"
                  >
                    顺延明天
                  </button>
                  <button
                    type="button"
                    class="tool-chip"
                    :class="{ active: getCarryoverDecision(task.id).decision_type === 'backlog' }"
                    @click="updateCarryoverDecision(task.id, 'backlog')"
                  >
                    回收集箱
                  </button>
                </div>
              </article>
            </div>
          </section>

          <section class="daily-ritual-block">
            <div class="group-head">
              <h3>Step 2 · 选择 Top 3 与承诺项</h3>
              <span>{{ ritualSelectionSummary.top3Tasks.length }}/3</span>
            </div>
            <p class="daily-ritual-note">Top 3 是今天必须推进的任务，承诺项表示今天准备做。</p>
            <div class="daily-ritual-list">
              <article v-for="task in ritualCandidateTasks" :key="`ritual-candidate-${task.id}`" class="daily-ritual-item">
                <div class="daily-ritual-item-copy">
                  <strong>{{ getTaskIdLabel(task) }} {{ task.title }}</strong>
                  <p>{{ task.weekly_goal?.title || task.description || task.list_name || '未填写描述' }}</p>
                  <div class="tick-meta">
                    <span v-if="task.is_overdue_carryover" class="meta-badge today-badge danger">延续事项</span>
                    <span v-if="task.weekly_goal?.title" class="meta-badge">◎ {{ task.weekly_goal.title }}</span>
                    <span v-if="formatTaskTimeRange(task)" class="meta-badge">🕒 {{ formatTaskTimeRange(task) }}</span>
                    <span class="meta-badge">⏳ {{ formatDuration(task.estimated_duration_minutes) }}</span>
                  </div>
                </div>
                <div class="daily-ritual-item-actions">
                  <button
                    type="button"
                    class="tool-chip"
                    :class="{ active: hasRitualTask(task.id, ritualForm.top3TaskIds) }"
                    @click="toggleRitualTop3(task.id)"
                  >
                    Top 3
                  </button>
                  <button
                    type="button"
                    class="tool-chip"
                    :class="{ active: hasRitualTask(task.id, ritualForm.committedTaskIds) }"
                    @click="toggleRitualCommitted(task.id)"
                  >
                    承诺项
                  </button>
                </div>
              </article>
            </div>
          </section>

          <section class="daily-ritual-block review">
            <div class="group-head">
              <h3>Step 3 · 审核今日负载</h3>
              <span>{{ formatDuration(ritualSelectionSummary.totalMinutes) }}</span>
            </div>
            <div class="ritual-chip-row">
              <span class="ritual-chip">总容量 {{ formatDuration(dailyRitual.capacity?.total_capacity_minutes || 0) }}</span>
              <span class="ritual-chip">剩余 {{ formatDuration(dailyRitual.capacity?.remaining_minutes || 0) }}</span>
              <span class="ritual-chip" :class="{ danger: dailyRitual.capacity?.has_overload }">
                {{ dailyRitual.capacity?.has_overload ? '已超载' : '未超载' }}
              </span>
            </div>
            <div class="daily-ritual-review-grid">
              <div>
                <p class="settings-panel-label">Top 3</p>
                <ul class="daily-ritual-picked">
                  <li v-for="task in ritualSelectionSummary.top3Tasks" :key="`picked-top3-${task.id}`">{{ task.title }}</li>
                  <li v-if="!ritualSelectionSummary.top3Tasks.length">尚未选择</li>
                </ul>
              </div>
              <div>
                <p class="settings-panel-label">承诺项</p>
                <ul class="daily-ritual-picked">
                  <li v-for="task in ritualSelectionSummary.committedTasks" :key="`picked-commit-${task.id}`">
                    {{ task.title }} · {{ formatDuration(task.estimated_duration_minutes) }}
                  </li>
                  <li v-if="!ritualSelectionSummary.committedTasks.length">尚未选择</li>
                </ul>
              </div>
            </div>
          </section>
        </div>

        <div v-else class="daily-ritual-body">
          <section class="daily-ritual-block">
            <div class="group-head">
              <h3>Step 1 · 今日回顾</h3>
              <span>{{ eveningCompletionOverview.top3_completed_count || 0 }}/{{ eveningCompletionOverview.top3_total_count || 0 }}</span>
            </div>
            <p class="daily-ritual-note">先确认今天的承诺完成了多少，再处理遗留事项。</p>
            <div class="ritual-chip-row">
              <span class="ritual-chip strong">Top 3 {{ eveningCompletionOverview.top3_completed_count || 0 }}/{{ eveningCompletionOverview.top3_total_count || 0 }}</span>
              <span class="ritual-chip">承诺项 {{ eveningCompletionOverview.committed_completed_count || 0 }}/{{ eveningCompletionOverview.committed_total_count || 0 }}</span>
              <span class="ritual-chip">今日完成 {{ eveningCompletedTasks.length }}</span>
            </div>
          </section>

          <section class="daily-ritual-block">
            <div class="group-head">
              <h3>Step 2 · 今日遗留处理</h3>
              <span>{{ eveningUnfinishedTasks.length }}</span>
            </div>
            <p class="daily-ritual-note">给未完成事项一个明确去向，避免明天继续堆积。</p>
            <div v-if="!eveningUnfinishedTasks.length" class="today-empty-state">今天没有需要处理的遗留事项。</div>
            <div v-else class="daily-ritual-list">
              <article v-for="task in eveningUnfinishedTasks" :key="`ritual-evening-${task.id}`" class="daily-ritual-item">
                <div class="daily-ritual-item-copy">
                  <strong>{{ getTaskIdLabel(task) }} {{ task.title }}</strong>
                  <p>{{ task.weekly_goal?.title || task.description || task.list_name || '未填写描述' }}</p>
                </div>
                <div class="daily-ritual-item-actions">
                  <button type="button" class="tool-chip" :class="{ active: getTaskDecision(task.id).decision_type === 'carryover' }" @click="updateTaskDecision(task.id, 'carryover')">明天继续</button>
                  <button type="button" class="tool-chip" :class="{ active: getTaskDecision(task.id).decision_type === 'defer' }" @click="updateTaskDecision(task.id, 'defer')">改期</button>
                  <button type="button" class="tool-chip" :class="{ active: getTaskDecision(task.id).decision_type === 'backlog' }" @click="updateTaskDecision(task.id, 'backlog')">回收集箱</button>
                  <button type="button" class="tool-chip" :class="{ active: getTaskDecision(task.id).decision_type === 'split' }" @click="updateTaskDecision(task.id, 'split')">待拆分</button>
                  <button type="button" class="tool-chip" :class="{ active: getTaskDecision(task.id).decision_type === 'drop' }" @click="updateTaskDecision(task.id, 'drop')">放弃</button>
                </div>
              </article>
            </div>
          </section>

          <section class="daily-ritual-block">
            <div class="group-head">
              <h3>Step 3 · 一句话复盘</h3>
              <span>2</span>
            </div>
            <p class="daily-ritual-note">记录今天最重要的偏差或结论，给明天和后续分析留上下文。</p>
            <div class="daily-ritual-review-grid single-column">
              <label class="stack-field">
                <span class="settings-panel-label">一句话复盘</span>
                <textarea v-model="ritualForm.reflectionNote" rows="3" placeholder="例如：下午会议打断较多，深度工作没有按计划完成。"></textarea>
              </label>
              <label class="stack-field">
                <span class="settings-panel-label">风险 / 阻塞</span>
                <textarea v-model="ritualForm.riskNote" rows="3" placeholder="例如：需求仍不稳定，明天需要先澄清接口边界。"></textarea>
              </label>
            </div>
          </section>

          <section class="daily-ritual-block review">
            <div class="group-head">
              <h3>Step 4 · 明日预排</h3>
              <span>{{ eveningSelectionSummary.tomorrowSeedTasks.length }}/3</span>
            </div>
            <p class="daily-ritual-note">今晚只圈定明天的候选和优先种子，明早再正式确认 Top 3。</p>
            <div class="daily-ritual-list">
              <article v-for="task in tomorrowCandidateTasks" :key="`ritual-tomorrow-${task.id}`" class="daily-ritual-item">
                <div class="daily-ritual-item-copy">
                  <strong>{{ getTaskIdLabel(task) }} {{ task.title }}</strong>
                  <p>{{ task.weekly_goal?.title || task.description || task.list_name || '未填写描述' }}</p>
                  <div class="tick-meta">
                    <span v-if="formatTaskTimeRange(task)" class="meta-badge">🕒 {{ formatTaskTimeRange(task) }}</span>
                    <span class="meta-badge">⏳ {{ formatDuration(task.estimated_duration_minutes) }}</span>
                  </div>
                </div>
                <div class="daily-ritual-item-actions">
                  <button type="button" class="tool-chip" :class="{ active: hasRitualTask(task.id, ritualForm.tomorrowTop3SeedTaskIds) }" @click="toggleTomorrowTop3Seed(task.id)">明日 Top 3 种子</button>
                  <button type="button" class="tool-chip" :class="{ active: hasRitualTask(task.id, ritualForm.tomorrowCandidateTaskIds) }" @click="toggleTomorrowCandidate(task.id)">明日候选</button>
                </div>
              </article>
            </div>
            <div class="daily-ritual-review-grid">
              <div>
                <p class="settings-panel-label">明日 Top 3 种子</p>
                <ul class="daily-ritual-picked">
                  <li v-for="task in eveningSelectionSummary.tomorrowSeedTasks" :key="`seed-${task.id}`">{{ task.title }}</li>
                  <li v-if="!eveningSelectionSummary.tomorrowSeedTasks.length">尚未选择</li>
                </ul>
              </div>
              <div>
                <p class="settings-panel-label">明日候选</p>
                <ul class="daily-ritual-picked">
                  <li v-for="task in eveningSelectionSummary.tomorrowCommittedTasks" :key="`candidate-${task.id}`">
                    {{ task.title }} · {{ formatDuration(task.estimated_duration_minutes) }}
                  </li>
                  <li v-if="!eveningSelectionSummary.tomorrowCommittedTasks.length">尚未选择</li>
                </ul>
              </div>
            </div>
          </section>
        </div>

        <section class="today-preview-footer">
          <div class="today-preview-footer-meta"></div>
          <div class="today-preview-footer-groups">
            <div class="today-preview-footer-actions today-preview-footer-actions-left"></div>
            <div class="today-preview-footer-actions today-preview-footer-actions-right">
              <button type="button" class="ghost-button compact" :disabled="actionLoading" @click="saveRitualDraft">保存草稿</button>
              <button type="button" class="primary-button compact" :disabled="actionLoading || (ritualMode === 'morning' ? !ritualSelectionSummary.top3Tasks.length : !ritualForm.tomorrowCandidateTaskIds.length)" @click="completeRitual">
                {{ ritualMode === 'evening' ? '确认晚间收尾' : '确认今日计划' }}
              </button>
            </div>
          </div>
        </section>
      </div>
    </div>
  </main>
</template>

<style>
.today-workspace {
  min-height: 100vh;
  display: grid;
  grid-template-columns: 88px minmax(0, 1fr);
  background:
    radial-gradient(circle at top right, rgba(255, 214, 122, 0.18), transparent 22%),
    linear-gradient(180deg, #fffdfa 0%, #f6f8fc 100%);
}

.today-content {
  padding: 24px 28px 28px;
  display: grid;
  gap: 12px;
}

.today-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  padding: 4px 2px;
}

.today-toolbar-main {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.today-toolbar-main strong {
  font-size: 26px;
  color: #172033;
}

.today-toolbar-chip {
  display: inline-flex;
  align-items: center;
  min-height: 28px;
  padding: 0 10px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.88);
  border: 1px solid rgba(216, 223, 235, 0.8);
  color: #5c687c;
  font-size: 12px;
  font-weight: 600;
}

.today-toolbar-actions {
  display: flex;
  gap: 8px;
}

.today-feedback {
  margin: 0;
  padding: 10px 12px;
  border-radius: 12px;
  font-size: 13px;
}

.today-feedback.success {
  background: rgba(23, 127, 83, 0.12);
  color: #166534;
}

.today-feedback.error {
  background: rgba(185, 28, 28, 0.12);
  color: #b91c1c;
}

.drift-alert-card {
  padding: 14px 16px;
  border: 1px solid rgba(226, 198, 116, 0.72);
  border-radius: 18px;
  background: linear-gradient(135deg, rgba(255, 248, 228, 0.96) 0%, rgba(255, 255, 255, 0.98) 100%);
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 14px;
}

.drift-alert-card.high {
  border-color: rgba(189, 72, 23, 0.36);
  background: linear-gradient(135deg, rgba(255, 233, 222, 0.97) 0%, rgba(255, 255, 255, 0.98) 100%);
}

.drift-alert-copy {
  display: grid;
  gap: 8px;
}

.drift-alert-copy strong {
  color: #172033;
  font-size: 16px;
}

.drift-alert-actions {
  display: grid;
  gap: 8px;
}

.drift-suggestion-list {
  display: grid;
  gap: 8px;
}

.drift-suggestion-item {
  display: grid;
  gap: 2px;
  padding: 8px 10px;
  border-radius: 12px;
  border: 1px solid rgba(226, 232, 240, 0.9);
  background: rgba(255, 255, 255, 0.86);
}

.drift-suggestion-item strong {
  font-size: 13px;
}

.drift-suggestion-item p {
  margin: 0;
  color: #334155;
  font-size: 13px;
}

.drift-suggestion-item small {
  color: #64748b;
  font-size: 12px;
}

.ritual-collapsed-toolbar {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}

.ritual-collapsed-button {
  min-height: 30px;
  padding: 0 12px;
  border: 1px solid rgba(203, 213, 225, 0.86);
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.95);
  color: #334155;
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
  transition: background-color 0.2s ease, border-color 0.2s ease;
}

.ritual-collapsed-button:hover {
  background: rgba(241, 245, 249, 0.92);
  border-color: rgba(148, 163, 184, 0.86);
}

.ritual-collapsed-button.attention {
  color: #9f1239;
  border-color: rgba(244, 114, 182, 0.6);
  background: rgba(255, 241, 242, 0.96);
  box-shadow: 0 0 0 0 rgba(244, 114, 182, 0.35);
  animation: ritualAttentionPulse 1.6s ease-in-out infinite;
}

@keyframes ritualAttentionPulse {
  0% {
    box-shadow: 0 0 0 0 rgba(244, 114, 182, 0.35);
  }
  70% {
    box-shadow: 0 0 0 8px rgba(244, 114, 182, 0);
  }
  100% {
    box-shadow: 0 0 0 0 rgba(244, 114, 182, 0);
  }
}

.ritual-summary-card {
  padding: 14px 16px;
  border: 1px solid rgba(216, 223, 235, 0.76);
  border-radius: 18px;
  background: linear-gradient(135deg, rgba(255, 244, 221, 0.94) 0%, rgba(255, 255, 255, 0.98) 100%);
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 16px;
}

.ritual-summary-card.completed {
  background: linear-gradient(135deg, rgba(232, 244, 238, 0.94) 0%, rgba(255, 255, 255, 0.98) 100%);
}

.ritual-summary-card.evening {
  background: linear-gradient(135deg, rgba(232, 240, 255, 0.94) 0%, rgba(255, 255, 255, 0.98) 100%);
}

.ritual-summary-copy {
  display: grid;
  gap: 8px;
}

.ritual-summary-copy strong {
  color: #172033;
  font-size: 16px;
}

.ritual-summary-actions {
  display: flex;
  align-items: center;
  gap: 8px;
}

.ritual-chip-row {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.ritual-chip {
  display: inline-flex;
  align-items: center;
  min-height: 30px;
  padding: 0 10px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.82);
  border: 1px solid rgba(216, 223, 235, 0.9);
  color: #465168;
  font-size: 12px;
  font-weight: 600;
}

.ritual-chip.strong {
  background: rgba(28, 80, 172, 0.1);
  border-color: rgba(28, 80, 172, 0.18);
  color: #1d4f9b;
}

.ritual-chip.danger {
  background: rgba(185, 28, 28, 0.1);
  border-color: rgba(185, 28, 28, 0.18);
  color: #b91c1c;
}

.today-layout {
  display: grid;
  grid-template-columns: minmax(0, 3fr) minmax(320px, 1fr);
  gap: 14px;
  align-items: start;
}

.today-list-column,
.today-timeline-panel {
  display: grid;
  gap: 12px;
  min-width: 0;
}

.today-list-panel,
.today-proposal-strip,
.today-timeline-panel {
  padding: 14px;
  border: 1px solid rgba(216, 223, 235, 0.76);
  border-radius: 18px;
  background: rgba(255, 255, 255, 0.88);
}

.today-list-panel.compact {
  padding-top: 12px;
}

.today-proposal-strip {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  background: linear-gradient(180deg, rgba(255, 248, 239, 0.96) 0%, rgba(255, 255, 255, 0.98) 100%);
}

.today-proposal-copy {
  display: grid;
  gap: 3px;
}

.today-proposal-copy strong {
  color: #5f4208;
}

.today-proposal-copy span,
.today-proposal-copy small {
  color: #8a6a2e;
}

.today-proposal-actions {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
  justify-content: flex-end;
}

.today-tick-row {
  cursor: default;
}

.today-tick-row.dragging {
  opacity: 0.5;
}

.today-task-preview {
  width: min(980px, calc(100vw - 28px));
  padding: 18px;
}

.today-preview-shell {
  display: grid;
  gap: 14px;
}

.today-preview-head {
  display: grid;
  gap: 8px;
  min-width: 0;
  width: 100%;
}

.today-preview-head-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: nowrap;
  width: 100%;
}

.today-preview-head-row h2 {
  margin: 0;
  flex: 0 0 auto;
}

.today-preview-head-inline {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  min-width: 0;
  flex: 1 1 auto;
}

.today-preview-head-actions {
  display: flex;
  align-items: center;
  gap: 8px;
  justify-content: flex-end;
  flex: 0 0 auto;
  margin-left: auto;
}

.today-preview-head-action {
  padding: 7px 11px;
  font-size: 12px;
  font-weight: 600;
}

.today-preview-card {
  gap: 10px;
}

.today-preview-grid {
  gap: 10px 12px;
}

.today-preview-tool-block {
  width: 100%;
}

.today-preview-tools {
  margin-top: 2px;
  display: grid;
  grid-auto-flow: column;
  grid-auto-columns: max-content;
  align-items: center;
  justify-content: start;
  gap: 10px;
  width: 100%;
  max-width: 100%;
  overflow-x: auto;
  overflow-y: hidden;
  white-space: nowrap;
  padding-bottom: 2px;
  -webkit-overflow-scrolling: touch;
  scrollbar-width: thin;
}

.today-preview-tools .tool-chip {
  flex: 0 0 auto;
  white-space: nowrap;
}

.today-preview-footer {
  display: flex;
  gap: 8px;
  justify-content: space-between;
  align-items: center;
  margin-top: 4px;
  flex-wrap: wrap;
}

.today-preview-footer-meta,
.today-preview-footer-actions {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
  align-items: center;
}

.today-preview-footer-groups {
  display: flex;
  gap: 16px;
  align-items: center;
  justify-content: space-between;
  flex: 1;
  flex-wrap: wrap;
}

.today-preview-footer-actions-left {
  justify-content: flex-start;
}

.today-preview-footer-actions-right {
  justify-content: flex-end;
}

.today-tick-row .tick-main {
  cursor: pointer;
}

.today-badge.ai {
  background: rgba(201, 133, 63, 0.14) !important;
  color: #9b5d1a !important;
}

.today-badge.top3 {
  background: rgba(28, 80, 172, 0.12) !important;
  color: #1d4f9b !important;
}

.today-badge.committed {
  background: rgba(31, 120, 94, 0.12) !important;
  color: #12735f !important;
}

.today-badge.danger {
  background: rgba(220, 38, 38, 0.12) !important;
  color: #b91c1c !important;
}

.today-empty-state {
  margin: 0;
  color: #6c788c;
  font-size: 13px;
}

.today-timeline-panel {
  padding: 12px;
}

.today-timeline-panel .group-head {
  margin-bottom: 6px;
}

.today-timeline-shell {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 64px;
  gap: 10px;
  width: 100%;
  min-width: 0;
  align-items: start;
}

.today-timeline-main {
  min-width: 0;
  width: 100%;
}

.today-time-axis-column {
  width: 64px;
  min-width: 64px;
}

.today-time-axis-head {
  height: 0;
}

.today-time-axis-slots {
  display: grid;
}

.today-time-axis-column .time-axis-slot span {
  left: 6px;
  right: auto;
}

.today-axis-grid {
  width: 100%;
  min-height: 1008px;
  border-top: 0;
  position: relative;
  border-radius: 14px;
  background:
    linear-gradient(180deg, rgba(255, 255, 255, 0.98) 0%, rgba(248, 250, 255, 0.98) 100%);
  overflow: hidden;
}

.today-axis-grid .time-axis-grid-line,
.today-axis-grid .time-axis-snap-line {
  width: 100%;
}

.today-axis-grid.drop-active {
  background: linear-gradient(180deg, rgba(54, 80, 207, 0.04) 0%, rgba(54, 80, 207, 0.01) 100%);
  border-radius: 12px;
}

.today-axis-grid .time-axis-grid-line {
  height: 56px;
  border-bottom: 1px solid rgba(216, 223, 235, 0.7);
}

.today-axis-task {
  cursor: pointer;
}

.today-axis-task:not(.suggestion) {
  cursor: grab;
}

.today-axis-task.dragging {
  cursor: grabbing;
  box-shadow: 0 14px 30px rgba(75, 107, 251, 0.24);
  transform: scale(1.015);
}

.today-axis-task.suggestion {
  border-style: dashed;
}

.daily-ritual-modal {
  width: min(960px, calc(100vw - 32px));
  display: grid;
  gap: 14px;
}

.daily-ritual-body {
  display: grid;
  gap: 12px;
  max-height: min(72vh, 760px);
  overflow: auto;
}

.daily-ritual-block {
  padding: 14px;
  border: 1px solid rgba(216, 223, 235, 0.76);
  border-radius: 18px;
  background: rgba(255, 255, 255, 0.96);
  display: grid;
  gap: 12px;
}

.daily-ritual-block.review {
  background: linear-gradient(180deg, rgba(249, 251, 255, 0.98) 0%, rgba(255, 255, 255, 0.98) 100%);
}

.daily-ritual-note {
  margin: 0;
  color: #5c687c;
  font-size: 13px;
}

.daily-ritual-list {
  display: grid;
  gap: 10px;
}

.daily-ritual-item {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  padding: 12px;
  border-radius: 14px;
  border: 1px solid rgba(226, 232, 240, 0.9);
  background: #fbfcfe;
}

.daily-ritual-item-copy {
  display: grid;
  gap: 6px;
  min-width: 0;
}

.daily-ritual-item-copy strong {
  color: #182235;
}

.daily-ritual-item-copy p {
  margin: 0;
  color: #5c687c;
  font-size: 13px;
}

.daily-ritual-item-actions {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
  justify-content: flex-end;
  align-items: flex-start;
}

.daily-ritual-review-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
}

.daily-ritual-review-grid.single-column {
  grid-template-columns: 1fr;
}

.daily-ritual-picked {
  margin: 0;
  padding-left: 18px;
  color: #334155;
  display: grid;
  gap: 6px;
}

.stack-field {
  display: grid;
  gap: 8px;
}

.stack-field textarea {
  width: 100%;
  min-height: 88px;
  border: 1px solid rgba(203, 213, 225, 0.9);
  border-radius: 14px;
  padding: 10px 12px;
  resize: vertical;
  font: inherit;
  color: #172033;
  background: #ffffff;
}

.stack-field textarea:focus {
  outline: 2px solid rgba(54, 80, 207, 0.16);
  border-color: rgba(54, 80, 207, 0.42);
}

.meta-ai-state {
  background: rgba(201, 133, 63, 0.14) !important;
  color: #9b5d1a !important;
  border: 1px solid rgba(201, 133, 63, 0.22);
}

.meta-ai-state.carryover {
  background: rgba(220, 38, 38, 0.12) !important;
  color: #b91c1c !important;
  border-color: rgba(220, 38, 38, 0.18);
}

@media (max-width: 1100px) {
  .today-layout {
    grid-template-columns: 1fr;
  }

  .drift-alert-card,
  .ritual-summary-card,
  .daily-ritual-item {
    grid-template-columns: 1fr;
    display: grid;
  }

  .daily-ritual-review-grid {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 1024px) {
  .today-workspace {
    grid-template-columns: 1fr;
  }

  .today-content {
    padding: 86px 16px 18px;
  }
}

@media (max-width: 720px) {
  .today-toolbar,
  .today-proposal-strip,
  .drift-alert-card,
  .ritual-collapsed-toolbar {
    flex-direction: column;
    align-items: flex-start;
  }

  .today-toolbar-actions,
  .today-proposal-actions {
    width: 100%;
    justify-content: flex-start;
  }

  .ritual-collapsed-button {
    min-width: auto;
  }

  .today-tick-row {
    grid-template-columns: 1fr;
  }

  .today-tick-row .tick-row-card {
    grid-template-columns: 24px 1fr;
  }

  .today-preview-grid {
    grid-template-columns: 1fr;
  }

  .today-task-preview {
    width: min(100vw - 16px, 100%);
    padding: 14px;
  }
}
</style>
