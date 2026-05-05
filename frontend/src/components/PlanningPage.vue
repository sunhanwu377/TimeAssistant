<script setup>
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import AppIcon from './AppIcon.vue'
import AppRail from './AppRail.vue'
import AppMobileTopbar from './AppMobileTopbar.vue'
import {
  buildWallClockDate,
  formatWallClockDateShort,
  formatWallClockRange,
  getTaskRangeForDay,
  parseDateParts,
} from '../utils/calendarDateTime.js'
import { renderMarkdown } from '../utils/markdown.js'
import { pickWeeklyReportId } from '../utils/planningSelection.js'
import { getStartOfWeek, normalizeWeekStartDay } from '../utils/weekStart.js'

const apiBase = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, '')

const props = defineProps({
  user: { type: Object, default: null },
  token: { type: String, default: '' },
  allTasks: { type: Array, default: () => [] },
  currentWeeklyGoals: { type: Array, default: () => [] },
  lists: { type: Array, default: () => [] },
  initialProposalId: { type: [String, Number, null], default: null },
  initialView: { type: String, default: 'plans' },
  initialWeeklyReportId: { type: [String, Number, null], default: null },
})

const emit = defineEmits(['back', 'open-today', 'open-settings', 'logout', 'view-change', 'proposal-change', 'weekly-report-change', 'weekly-goals-change'])

const loading = ref(false)
const actionLoading = ref(false)
const proposals = ref([])
const weeklyReports = ref([])
const weeklyGoals = ref(Array.isArray(props.currentWeeklyGoals) ? props.currentWeeklyGoals : [])
const selectedWeeklyGoalId = ref('')
const openGoalMenuId = ref('')
const goalEditModalOpen = ref(false)
const deleteGoalConfirmOpen = ref(false)
const goalTaskPreviewOpenPanel = ref('')
const selectedProposalId = ref(props.initialProposalId ? String(props.initialProposalId) : '')
const selectedWeeklyReportId = ref(props.initialWeeklyReportId ? String(props.initialWeeklyReportId) : '')
const activeView = ref(['plans', 'goals', 'weekly'].includes(props.initialView) ? props.initialView : 'plans')
const planningHorizonDays = ref(3)
const weekStartDay = ref('monday')
const message = ref('')
const error = ref('')
const weeklyGoalWindow = ref({ week_start_date: '', week_end_date: '' })
const newWeeklyGoalTitle = ref('')
const weeklyGoalForm = reactive({
  title: '',
  description: '',
  status: 'active',
})
const previewGoalTask = ref(null)
const previewGoalTaskForm = reactive({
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
const weeklySummaryMeta = ref(null)
const dailyCapacity = ref(null)
const openExplanationKey = ref('')
const openCapacityMarkerKey = ref('')
const openCapacitySegmentKey = ref('')
const capacityDetailsOpen = ref(false)
const planGenerationState = ref({
  can_generate: true,
  reason: '',
  has_new_inbox_tasks: false,
  latest_proposal: null,
})
const rejectModalOpen = ref(false)
const rejectFeedback = ref('')

const planningPriorityMeta = {
  high: { label: '高', icon: '🔴' },
  medium: { label: '中', icon: '🟡' },
  low: { label: '低', icon: '🟢' },
}

const planningTaskStatusMeta = {
  pending: { label: '待办', icon: '○', tone: 'pending' },
  not_started: { label: '未开始', icon: '◔', tone: 'not-started' },
  in_progress: { label: '进行中', icon: '◑', tone: 'in-progress' },
  overdue: { label: '已过期', icon: '⚠', tone: 'overdue' },
  completed: { label: '已完成', icon: '✓', tone: 'completed' },
}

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
  const response = await fetch(`${apiBase}${path}`, { ...options, headers })
  const data = await response.json().catch(() => ({}))
  if (!response.ok) {
    throw new Error(data.message || 'Request failed')
  }
  return data
}

function formatDateTimeShort(dateText) {
  return formatWallClockDateShort(dateText)
}

function formatDateOnly(dateText) {
  return String(dateText || '').split('T')[0] || '-'
}

function toDateTimeLocalInputValue(value) {
  return value ? String(value).replace('Z', '').slice(0, 16) : ''
}

function formatEstimatedDuration(value) {
  const minutes = Number(value || 0)
  if (!minutes || Number.isNaN(minutes) || minutes <= 0) {
    return ''
  }
  if (minutes < 60) {
    return `${minutes} 分钟`
  }
  const hours = Math.floor(minutes / 60)
  const remainingMinutes = minutes % 60
  if (!remainingMinutes) {
    return `${hours} 小时`
  }
  return `${hours} 小时 ${remainingMinutes} 分钟`
}

function formatCapacityValue(value) {
  return formatEstimatedDuration(value) || '0 分钟'
}

function formatCapacityUsage(ratio) {
  const value = Number(ratio || 0)
  return `${Math.max(0, Math.min(100, Math.round(value * 100)))}%`
}

function formatPercent(value) {
  const normalized = Number(value || 0)
  if (Number.isNaN(normalized) || normalized <= 0) {
    return '0%'
  }
  return `${(normalized * 100).toFixed(normalized >= 0.1 ? 0 : 1)}%`
}

function getPlanningPriorityMeta(priority) {
  const normalized = String(priority || 'medium').toLowerCase()
  return planningPriorityMeta[normalized] || planningPriorityMeta.medium
}

function getPlanningTaskStatusMeta(status) {
  return planningTaskStatusMeta[String(status || 'pending')] || planningTaskStatusMeta.pending
}

function getGoalStatusLabel(status) {
  if (status === 'completed') return '已完成'
  if (status === 'archived') return '已归档'
  return '进行中'
}

function getPrioritySelectClass(value) {
  const normalized = String(value || 'medium').toLowerCase()
  if (normalized === 'high') return 'priority-high'
  if (normalized === 'low') return 'priority-low'
  return 'priority-medium'
}

function normalizeTagText(value) {
  return String(value || '')
    .split(/[\s,，#]+/)
    .map((item) => item.trim())
    .filter(Boolean)
}

function openGoalTaskPreview(task) {
  if (!task) {
    return
  }
  previewGoalTask.value = task
  previewGoalTaskForm.title = String(task.title || '')
  previewGoalTaskForm.list_id = String(task.list_id || '')
  previewGoalTaskForm.priority = String(task.priority || 'medium')
  previewGoalTaskForm.weekly_goal_id = task.weekly_goal_id ? String(task.weekly_goal_id) : ''
  previewGoalTaskForm.start_at = toDateTimeLocalInputValue(task.start_at)
  previewGoalTaskForm.due_date = toDateTimeLocalInputValue(task.due_date)
  previewGoalTaskForm.estimated_duration_minutes = String(task.estimated_duration_minutes || '')
  previewGoalTaskForm.status = String(task.status || 'pending')
  previewGoalTaskForm.description = String(task.description || '')
  previewGoalTaskForm.tags_text = Array.isArray(task.tags) ? task.tags.join(' ') : ''
  goalTaskPreviewOpenPanel.value = ''
}

function closeGoalTaskPreview() {
  previewGoalTask.value = null
  goalTaskPreviewOpenPanel.value = ''
}

function toggleGoalTaskPreviewPanel(panel) {
  goalTaskPreviewOpenPanel.value = goalTaskPreviewOpenPanel.value === panel ? '' : panel
}

async function saveGoalTaskPreview() {
  if (!previewGoalTask.value) {
    return
  }
  actionLoading.value = true
  try {
    const payload = {
      title: previewGoalTaskForm.title || previewGoalTask.value.title,
      list_id: previewGoalTaskForm.list_id ? Number(previewGoalTaskForm.list_id) : previewGoalTask.value.list_id,
      priority: previewGoalTaskForm.priority || previewGoalTask.value.priority || 'medium',
      weekly_goal_id: previewGoalTaskForm.weekly_goal_id ? Number(previewGoalTaskForm.weekly_goal_id) : null,
      start_at: previewGoalTaskForm.start_at || null,
      due_date: previewGoalTaskForm.due_date || null,
      estimated_duration_minutes: previewGoalTaskForm.estimated_duration_minutes
        ? Number(previewGoalTaskForm.estimated_duration_minutes)
        : null,
      description: previewGoalTaskForm.description || null,
      tags: normalizeTagText(previewGoalTaskForm.tags_text),
      status: previewGoalTaskForm.status || previewGoalTask.value.status || 'pending',
    }
    const updated = await request(`/api/tasks/${previewGoalTask.value.id}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    })
    previewGoalTask.value = updated
    await loadWeeklyGoals()
    emit('weekly-goals-change')
    setMessage('任务详情已更新')
  } catch (err) {
    setError(err.message)
  } finally {
    actionLoading.value = false
  }
}

function formatCapacityDateLabel(value) {
  if (!value) {
    return ''
  }
  return formatWallClockDateShort(`${value}T00:00:00`)
}

function shiftDateKey(value, offsetDays) {
  const parts = parseDateParts(value)
  if (!parts) {
    return ''
  }
  const date = new Date(parts.year, parts.month - 1, parts.day)
  date.setDate(date.getDate() + offsetDays)
  return [
    date.getFullYear(),
    String(date.getMonth() + 1).padStart(2, '0'),
    String(date.getDate()).padStart(2, '0'),
  ].join('-')
}

function getCapacitySegments(capacity) {
  const windows = Array.isArray(capacity?.time_windows) ? capacity.time_windows : []
  const segments = []
  for (const window of windows) {
    segments.push({
      kind: window.kind || 'core_work',
      label: window.label || '时段',
      start: String(window?.start || ''),
      end: String(window?.end || ''),
      duration_minutes: Number(window?.duration_minutes || 0),
      occupied_minutes: Number(window?.occupied_minutes || 0),
      remaining_minutes: Number(window?.remaining_minutes || 0),
      usage_ratio: Number(window?.usage_ratio || 0),
      has_overload: Boolean(window?.has_overload),
    })
  }
  return segments
}

function getTaskIdLabel(task) {
  const taskId = Number(task?.id || 0)
  return taskId > 0 ? `#${taskId}` : '#-'
}

function getTaskMarkerStyle(task) {
  const list = props.lists.find((item) => String(item.id) === String(task?.list_id))
  const palette = ['#3650cf', '#2f855a', '#b7791f', '#b83280', '#0f766e', '#c05621']
  const raw = String(list?.id ?? task?.list_id ?? '0')
  let hash = 0
  for (const char of raw) {
    hash = ((hash * 31) + char.charCodeAt(0)) >>> 0
  }
  const accent = list?.color || palette[hash % palette.length]
  return {
    '--marker-accent': accent || '#3650cf',
    '--marker-border': accent || '#d9e2f2',
  }
}

function parseClockMinutes(value) {
  const match = String(value || '').match(/^(\d{2}):(\d{2})$/)
  if (!match) {
    return 0
  }
  return (Number(match[1]) * 60) + Number(match[2])
}

function getCapacityMarkers(capacity, segment, tasks) {
  const dateKey = String(capacity?.date || '')
  if (!dateKey || !segment?.duration_minutes) {
    return []
  }
  const segmentStart = parseClockMinutes(segment.start)
  const segmentEnd = parseClockMinutes(segment.end)
  if (segmentEnd <= segmentStart) {
    return []
  }

  return (tasks || [])
    .filter((task) => task && task.status !== 'completed')
    .map((task) => {
      const range = getTaskRangeForDay(task, dateKey)
      if (!range) {
        return null
      }
      const markerMinute = Math.min(Math.max(range.startMinutes, segmentStart), Math.max(segmentStart, segmentEnd - 1))
      if (markerMinute < segmentStart || markerMinute >= segmentEnd) {
        return null
      }
      const left = ((markerMinute - segmentStart) / (segmentEnd - segmentStart)) * 100
      return {
        key: `${dateKey}-${task.id}-${segment.start}-${segment.end}`,
        task,
        left,
      }
    })
    .filter((item) => Boolean(item))
}

function getDailyCapacityMarkers(capacity, tasks) {
  const dateKey = String(capacity?.date || '')
  if (!dateKey) {
    return []
  }

  return (tasks || [])
    .filter((task) => task && task.status !== 'completed')
    .map((task) => {
      const range = getTaskRangeForDay(task, dateKey)
      if (!range) {
        return null
      }
      const markerMinute = Math.min(Math.max(range.startMinutes, 0), 1439)
      return {
        key: `${dateKey}-${task.id}-day`,
        task,
        left: (markerMinute / 1440) * 100,
      }
    })
    .filter((item) => Boolean(item))
}

function toggleCapacityMarker(key) {
  openCapacityMarkerKey.value = openCapacityMarkerKey.value === key ? '' : key
}

function isCapacityMarkerOpen(key) {
  return openCapacityMarkerKey.value === key
}

function toggleCapacitySegment(key) {
  openCapacitySegmentKey.value = openCapacitySegmentKey.value === key ? '' : key
}

function isCapacitySegmentOpen(key) {
  return openCapacitySegmentKey.value === key
}

function getCapacityBarStyle(minutes, ratio, minimumPercent = 10) {
  const occupied = Number(minutes || 0)
  const percentage = Number.isFinite(Number(ratio)) ? Math.round(Number(ratio) * 100) : 0
  return {
    width: `${Math.min(100, Math.max(occupied > 0 ? minimumPercent : 0, percentage))}%`,
    minWidth: occupied > 0 ? '12px' : '0',
  }
}

function formatTokenText(item) {
  const total = Number(item?.total_tokens || 0)
  const prompt = Number(item?.prompt_tokens || 0)
  const completion = Number(item?.completion_tokens || 0)
  if (!total && !prompt && !completion) {
    return 'Token: -'
  }
  return `Token: ${total}（输入 ${prompt} / 输出 ${completion}）`
}

function getPlanningHorizonLabel(days) {
  const normalized = Number(days || 3)
  if (normalized === 1) return '一日'
  if (normalized === 3) return '三日'
  if (normalized === 5) return '五日'
  return `${normalized}日`
}

function getProposalDayCount(proposal) {
  const start = buildWallClockDate(parseDateParts(proposal?.window_start_at))
  const end = buildWallClockDate(parseDateParts(proposal?.window_end_at))
  if (!start || !end || Number.isNaN(start.getTime()) || Number.isNaN(end.getTime())) {
    return Number(planningHorizonDays.value || 3)
  }
  const diff = Math.round((end.getTime() - start.getTime()) / (24 * 60 * 60 * 1000))
  return Math.max(1, diff + 1)
}

const currentPlanningLabel = computed(() => getPlanningHorizonLabel(planningHorizonDays.value))

const selectedProposalCapacity = computed(() => {
  return selectedProposal.value?.raw_response?.capacity_overview || null
})

const selectedProposalCapacityWarnings = computed(() => {
  const overloadedDays = selectedProposalCapacity.value?.overloaded_days || []
  return overloadedDays.map((item) => {
    return `${item.date} 超出 ${formatCapacityValue(item.over_capacity_minutes)}`
  })
})

function toDateKey(dateText) {
  if (!dateText) {
    return ''
  }
  return String(dateText).slice(0, 10)
}

const weeklyReportRange = computed(() => {
  const now = new Date()
  const start = getStartOfWeek(now, weekStartDay.value)
  start.setHours(0, 0, 0, 0)
  const end = new Date(start)
  end.setDate(start.getDate() + 6)
  end.setHours(23, 59, 59, 0)
  const format = (value) => {
    return [
      value.getFullYear(),
      String(value.getMonth() + 1).padStart(2, '0'),
      String(value.getDate()).padStart(2, '0'),
    ].join('-') + `T${String(value.getHours()).padStart(2, '0')}:${String(value.getMinutes()).padStart(2, '0')}:${String(value.getSeconds()).padStart(2, '0')}`
  }
  return { start_at: format(start), end_at: format(end) }
})

const selectedProposal = computed(() => {
  return proposals.value.find((item) => String(item.id) === String(selectedProposalId.value)) || proposals.value[0] || null
})

const deferredTasks = computed(() => {
  const items = selectedProposal.value?.raw_response?.deferred_tasks || []
  return items
    .map((item) => {
      const task = resolveTask(item?.id || item?.task_id)
      if (!task) {
        return null
      }
      return {
        ...task,
        reasoning: String(item?.reasoning || ''),
      }
    })
    .filter((task) => Boolean(task))
})

const selectedProposalExecutionStats = computed(() => {
  const proposal = selectedProposal.value
  if (!proposal) {
    return []
  }

  const totalCandidates = Number(proposal.suggestions?.length || 0) + Number(deferredTasks.value.length || 0)
  const acceptedCount = Number(proposal.suggestions?.length || 0)
  const completionRate = totalCandidates > 0 ? acceptedCount / totalCandidates : 0

  const overloadedDays = selectedProposalCapacity.value?.overloaded_days || []
  const overloadMinutes = overloadedDays.reduce((sum, item) => sum + Number(item?.over_capacity_minutes || 0), 0)

  let contextSwitches = Number(proposal?.raw_response?.context_switch_count || 0)
  if (!contextSwitches) {
    let previousListName = ''
    for (const day of proposalDays.value) {
      for (const item of proposalAgenda.value[day.key] || []) {
        const listName = String(item?.list_name || '')
        if (listName && previousListName && listName !== previousListName) {
          contextSwitches += 1
        }
        if (listName) {
          previousListName = listName
        }
      }
    }
  }

  return [
    {
      label: '完成率预测',
      value: formatPercent(completionRate),
      hint: `本周期安排 ${acceptedCount} / 候选 ${totalCandidates}`,
    },
    {
      label: '过载分钟',
      value: String(overloadMinutes),
      hint: overloadedDays.length ? `${overloadedDays.length} 天超出容量` : '无容量过载',
    },
    {
      label: '切换次数',
      value: String(contextSwitches),
      hint: '按清单切换估算执行上下文成本',
    },
  ]
})

const selectedProposalChangePreview = computed(() => {
  const proposal = selectedProposal.value
  if (!proposal) {
    return []
  }
  return (proposal.suggestions || []).map((suggestion) => {
    const task = resolveTask(suggestion.task_id)
    const title = task?.title || `任务 #${suggestion.task_id}`
    return {
      key: `change-${suggestion.id}`,
      title,
      time: formatWallClockRange(suggestion.proposed_start_at, suggestion.proposed_due_date),
      listName: resolveListName(suggestion.proposed_list_id || task?.list_id),
      reasoning: suggestion.reasoning || suggestion.raw_response?.reasoning || '',
    }
  })
})

const selectedWeeklyReport = computed(() => {
  return weeklyReports.value.find((item) => String(item.id) === String(selectedWeeklyReportId.value))
    || weeklySummaryMeta.value
    || weeklyReports.value[0]
    || null
})

const selectedWeeklyQualityCards = computed(() => {
  const stats = selectedWeeklyReport.value?.weekly_stats || {}
  const quality = stats?.quality_metrics || {}
  return [
    {
      label: '计划命中率',
      value: formatPercent(quality.plan_hit_rate),
      hint: `按时完成 ${Number(stats.completed_on_time_count || 0)} / 已排期 ${Number(stats.scheduled_task_count || 0)}`,
    },
    {
      label: '延期完成率',
      value: formatPercent(quality.late_completion_rate),
      hint: `延期完成 ${Number(stats.completed_late_count || 0)} 项`,
    },
    {
      label: '未完成率',
      value: formatPercent(quality.unfinished_rate),
      hint: `周末仍未完成 ${Number(stats.pending_scheduled_task_count || 0)} 项`,
    },
    {
      label: '改期次数',
      value: String(Number(quality.reschedule_count || 0)),
      hint: '本周任务日程被调整的累计次数',
    },
  ]
})

const planSummaryStats = computed(() => {
  const totalTokens = proposals.value.reduce((sum, item) => sum + Number(item?.total_tokens || 0), 0)
  const pendingCount = proposals.value.filter((item) => item.status === 'pending').length
  const rejectedCount = proposals.value.filter((item) => item.status === 'rejected').length
  const latestStatus = String(planGenerationState.value.latest_proposal?.status || '').toLowerCase()
  let statusLabel = '可生成新预案'
  let statusHint = planGenerationState.value.reason || '等待新的收集箱变化'
  if (latestStatus === 'pending') {
    statusLabel = '待接受'
    statusHint = `当前有待确认的${currentPlanningLabel.value}规划预案`
  } else if (latestStatus === 'accepted') {
    statusLabel = '已接受'
    statusHint = '最近一份预案已经确认并生效'
  } else if (latestStatus === 'rejected') {
    statusLabel = '已拒绝'
    statusHint = '可以结合反馈重新生成下一份预案'
  }
  if (planGenerationState.value.can_generate && latestStatus !== 'accepted') {
    statusLabel = latestStatus === 'rejected' ? '待重新生成' : '可生成新预案'
  }
  return [
    { label: '历史预案', value: String(proposals.value.length), hint: pendingCount ? `${pendingCount} 份待确认` : '暂无待确认预案' },
    { label: '累计 Token', value: String(totalTokens || 0), hint: rejectedCount ? `${rejectedCount} 份已拒绝` : '历史反馈已累计' },
    { label: '当前状态', value: statusLabel, hint: statusHint },
  ]
})

const weeklySummaryStats = computed(() => {
  const totalTokens = weeklyReports.value.reduce((sum, item) => sum + Number(item?.total_tokens || 0), 0)
  const currentWeekStatus = weeklySummaryMeta.value?.id ? '已生成' : '未生成'
  return [
    { label: '历史周报', value: String(weeklyReports.value.length), hint: weeklyReports.value.length ? '可直接切换预览' : '暂无历史记录' },
    { label: '累计 Token', value: String(totalTokens || 0), hint: selectedWeeklyReport.value?.total_tokens ? `当前 ${selectedWeeklyReport.value.total_tokens}` : '等待首次生成' },
    { label: '本周状态', value: currentWeekStatus, hint: weeklySummaryMeta.value?.id ? `生成于 ${formatDateTimeShort(weeklySummaryMeta.value.created_at)}` : '可手动生成一次' },
  ]
})

const selectedWeeklyGoal = computed(() => {
  return weeklyGoals.value.find((item) => String(item.id) === String(selectedWeeklyGoalId.value))
    || weeklyGoals.value[0]
    || null
})

const weeklyGoalSummaryStats = computed(() => {
  const completedCount = weeklyGoals.value.filter((item) => item.status === 'completed').length
  const linkedTaskCount = weeklyGoals.value.reduce((sum, item) => sum + Number(item?.task_count || 0), 0)
  return [
    { label: '本周目标', value: String(weeklyGoals.value.length), hint: weeklyGoalWindow.value.week_start_date ? `${weeklyGoalWindow.value.week_start_date} - ${weeklyGoalWindow.value.week_end_date}` : '当前周范围' },
    { label: '已完成目标', value: String(completedCount), hint: weeklyGoals.value.length ? '可在右侧维护状态' : '先创建本周目标' },
    { label: '关联任务', value: String(linkedTaskCount), hint: linkedTaskCount ? '任务详情里可绑定目标' : '当前还没有关联任务' },
  ]
})

const planningPageTitle = computed(() => {
  if (activeView.value === 'weekly') return '周报'
  if (activeView.value === 'goals') return '周目标'
  return `${currentPlanningLabel.value}规划`
})

const planningHeroStats = computed(() => {
  if (activeView.value === 'weekly') return weeklySummaryStats.value
  if (activeView.value === 'goals') return weeklyGoalSummaryStats.value
  return planSummaryStats.value
})

const proposalDays = computed(() => {
  if (!selectedProposal.value) {
    return []
  }
  const start = buildWallClockDate(parseDateParts(selectedProposal.value.window_start_at))
  if (!start || Number.isNaN(start.getTime())) {
    return []
  }
  return Array.from({ length: getProposalDayCount(selectedProposal.value) }, (_, offset) => {
    const date = new Date(start)
    date.setUTCDate(start.getUTCDate() + offset)
    const key = [
      date.getUTCFullYear(),
      String(date.getUTCMonth() + 1).padStart(2, '0'),
      String(date.getUTCDate()).padStart(2, '0'),
    ].join('-')
    return {
      key,
      label: `${date.getUTCMonth() + 1}/${date.getUTCDate()} 周${['日', '一', '二', '三', '四', '五', '六'][date.getUTCDay()]}`,
    }
  })
})

function resolveTask(taskId) {
  return props.allTasks.find((item) => String(item.id) === String(taskId)) || null
}

function resolveListName(listId) {
  return props.lists.find((item) => String(item.id) === String(listId))?.name || '-'
}

function toggleExplanation(key) {
  openExplanationKey.value = openExplanationKey.value === key ? '' : key
}

function isExplanationOpen(key) {
  return openExplanationKey.value === key
}

function closeExplanationOnOutsideClick(event) {
  if (!(event.target instanceof Element)) {
    return
  }
  if (!event.target.closest('.capacity-task-marker')) {
    openCapacityMarkerKey.value = ''
  }
  if (event.target.closest('.planning-explanation-wrap')) {
    return
  }
  if (!event.target.closest('.planning-goal-menu-wrap')) {
    closeGoalMenu()
  }
  openExplanationKey.value = ''
}

const proposalAgenda = computed(() => {
  if (!selectedProposal.value) {
    return {}
  }
  const agenda = {}
  const fixedIds = selectedProposal.value.raw_response?.fixed_task_ids || []
  for (const taskId of fixedIds) {
    const task = resolveTask(taskId)
    if (!task || !task.start_at) continue
    const key = toDateKey(task.start_at)
    if (!agenda[key]) agenda[key] = []
    agenda[key].push({
      id: `fixed-${task.id}`,
      title: task.title,
      start_at: task.start_at,
      due_date: task.due_date,
      list_name: resolveListName(task.list_id),
      priority: task.priority,
      estimated_duration_minutes: task.estimated_duration_minutes,
      tone: 'fixed',
      status: '固定任务',
      source_kind: 'fixed',
      needs_reminder: Boolean(task.notify_enabled),
    })
  }
  for (const suggestion of selectedProposal.value.suggestions || []) {
    const task = resolveTask(suggestion.task_id)
    const key = toDateKey(suggestion.proposed_start_at)
    if (!agenda[key]) agenda[key] = []
    agenda[key].push({
      id: `suggestion-${suggestion.id}`,
      title: task?.title || `任务 #${suggestion.task_id}`,
      start_at: suggestion.proposed_start_at,
      due_date: suggestion.proposed_due_date,
      list_name: resolveListName(suggestion.proposed_list_id || task?.list_id),
      priority: suggestion.proposed_priority || task?.priority,
      estimated_duration_minutes: task?.estimated_duration_minutes,
      tone: 'proposal',
      status: selectedProposal.value.status === 'pending' ? '待确认' : selectedProposal.value.status === 'accepted' ? '已接受' : '已拒绝',
      source_kind: 'ai',
      needs_reminder: Boolean(suggestion.proposed_notify_enabled),
      reasoning: suggestion.reasoning || suggestion.raw_response?.reasoning || '',
    })
  }
  for (const key of Object.keys(agenda)) {
    agenda[key].sort((a, b) => String(a.start_at).localeCompare(String(b.start_at)))
  }
  return agenda
})

async function loadProposals() {
  loading.value = true
  try {
    const data = await request('/api/llm/plan-proposals')
    proposals.value = data.filter((item) => String(item.status || '').toLowerCase() !== 'failed')
    if (!selectedProposalId.value && proposals.value.length) {
      selectedProposalId.value = String(proposals.value[0].id)
    }
    if (selectedProposalId.value && !proposals.value.some((item) => String(item.id) === String(selectedProposalId.value))) {
      selectedProposalId.value = proposals.value.length ? String(proposals.value[0].id) : ''
    }
  } catch (err) {
    setError(err.message)
  } finally {
    loading.value = false
  }
}

async function loadPlanGenerationState() {
  try {
    planGenerationState.value = await request('/api/llm/plan-proposals/state')
  } catch (err) {
    setError(err.message)
  }
}

async function loadUserPreferences() {
  try {
    const data = await request('/api/user-preferences')
    planningHorizonDays.value = Number(data?.preference?.planning_horizon_days || 3)
    weekStartDay.value = normalizeWeekStartDay(data?.preference?.week_start_day)
  } catch (err) {
    setError(err.message)
  }
}

async function loadWeeklySummary() {
  try {
    const query = new URLSearchParams(weeklyReportRange.value).toString()
    weeklySummaryMeta.value = await request(`/api/llm/weekly-summary?${query}`)
    selectedWeeklyReportId.value = pickWeeklyReportId(
      selectedWeeklyReportId.value,
      weeklyReports.value,
      weeklySummaryMeta.value?.id,
    )
  } catch (err) {
    if (String(err.message) !== 'Weekly summary not found') {
      setError(err.message)
    }
    weeklySummaryMeta.value = null
    selectedWeeklyReportId.value = pickWeeklyReportId(
      selectedWeeklyReportId.value,
      weeklyReports.value,
      '',
    )
  }
}

async function loadDailyCapacity() {
  try {
    const query = dailyCapacity.value?.date ? `?date=${dailyCapacity.value.date}` : ''
    dailyCapacity.value = await request(`/api/tasks/daily-capacity${query}`)
  } catch (err) {
    setError(err.message)
  }
}

async function shiftDailyCapacityDate(offsetDays) {
  const currentDate = dailyCapacity.value?.date
  if (!currentDate) {
    await loadDailyCapacity()
    return
  }
  const targetDate = shiftDateKey(currentDate, offsetDays)
  if (!targetDate) {
    return
  }
  try {
    dailyCapacity.value = await request(`/api/tasks/daily-capacity?date=${targetDate}`)
  } catch (err) {
    setError(err.message)
  }
}

async function loadWeeklyReports() {
  try {
    weeklyReports.value = await request('/api/llm/weekly-summaries')
    selectedWeeklyReportId.value = pickWeeklyReportId(
      selectedWeeklyReportId.value,
      weeklyReports.value,
      weeklySummaryMeta.value?.id,
    )
  } catch (err) {
    setError(err.message)
  }
}

function applyWeeklyGoalToForm(goal) {
  weeklyGoalForm.title = String(goal?.title || '')
  weeklyGoalForm.description = String(goal?.description || '')
  weeklyGoalForm.status = String(goal?.status || 'active')
}

function toggleGoalMenu(goalId) {
  openGoalMenuId.value = openGoalMenuId.value === String(goalId) ? '' : String(goalId)
}

function closeGoalMenu() {
  openGoalMenuId.value = ''
}

function openGoalEdit(goal) {
  if (!goal) {
    return
  }
  selectedWeeklyGoalId.value = String(goal.id)
  applyWeeklyGoalToForm(goal)
  goalEditModalOpen.value = true
  deleteGoalConfirmOpen.value = false
  closeGoalMenu()
}

function closeGoalEditModal() {
  goalEditModalOpen.value = false
  applyWeeklyGoalToForm(selectedWeeklyGoal.value || null)
}

function openDeleteGoalConfirm(goal) {
  if (!goal) {
    return
  }
  selectedWeeklyGoalId.value = String(goal.id)
  applyWeeklyGoalToForm(goal)
  deleteGoalConfirmOpen.value = true
  goalEditModalOpen.value = false
  closeGoalMenu()
}

function closeDeleteGoalConfirm() {
  deleteGoalConfirmOpen.value = false
}

async function loadWeeklyGoals() {
  try {
    const data = await request('/api/weekly-goals/current')
    weeklyGoalWindow.value = {
      week_start_date: String(data?.week_start_date || ''),
      week_end_date: String(data?.week_end_date || ''),
    }
    weeklyGoals.value = Array.isArray(data?.items) ? data.items : []
    if (!weeklyGoals.value.length) {
      selectedWeeklyGoalId.value = ''
      applyWeeklyGoalToForm(null)
      return
    }
    if (!weeklyGoals.value.some((item) => String(item.id) === String(selectedWeeklyGoalId.value))) {
      selectedWeeklyGoalId.value = String(weeklyGoals.value[0].id)
    }
    applyWeeklyGoalToForm(
      weeklyGoals.value.find((item) => String(item.id) === String(selectedWeeklyGoalId.value))
        || weeklyGoals.value[0],
    )
  } catch (err) {
    setError(err.message)
  }
}

async function createWeeklyGoal() {
  const title = String(newWeeklyGoalTitle.value || '').trim()
  if (!title) {
    setError('请输入周目标标题')
    return
  }
  actionLoading.value = true
  try {
    const data = await request('/api/weekly-goals', {
      method: 'POST',
      body: JSON.stringify({
        title,
        description: null,
        status: 'active',
      }),
    })
    await loadWeeklyGoals()
    selectedWeeklyGoalId.value = String(data.id)
    newWeeklyGoalTitle.value = ''
    emit('weekly-goals-change')
    setMessage('已创建本周目标')
  } catch (err) {
    setError(err.message)
  } finally {
    actionLoading.value = false
  }
}

async function updateWeeklyGoal() {
  if (!selectedWeeklyGoal.value) {
    return
  }
  actionLoading.value = true
  try {
    await request(`/api/weekly-goals/${selectedWeeklyGoal.value.id}`, {
      method: 'PATCH',
      body: JSON.stringify({
        title: weeklyGoalForm.title || selectedWeeklyGoal.value.title,
        description: weeklyGoalForm.description || null,
        status: weeklyGoalForm.status || 'active',
      }),
    })
    await loadWeeklyGoals()
    goalEditModalOpen.value = false
    emit('weekly-goals-change')
    setMessage('已更新周目标')
  } catch (err) {
    setError(err.message)
  } finally {
    actionLoading.value = false
  }
}

async function deleteWeeklyGoal() {
  if (!selectedWeeklyGoal.value) {
    return
  }
  actionLoading.value = true
  try {
    await request(`/api/weekly-goals/${selectedWeeklyGoal.value.id}`, {
      method: 'DELETE',
    })
    await loadWeeklyGoals()
    deleteGoalConfirmOpen.value = false
    emit('weekly-goals-change')
    setMessage('已删除周目标')
  } catch (err) {
    setError(err.message)
  } finally {
    actionLoading.value = false
  }
}

function applyWeeklySummary(data, defaultMessage = '') {
  weeklySummaryMeta.value = data
  selectedWeeklyReportId.value = pickWeeklyReportId(
    selectedWeeklyReportId.value,
    weeklyReports.value,
    data?.id,
  )
  if (defaultMessage) {
    setMessage(defaultMessage)
  }
}

async function generatePlanProposal() {
  if (!planGenerationState.value.can_generate) {
    setError(planGenerationState.value.reason || `当前不能重复生成${currentPlanningLabel.value}规划`)
    return
  }
  actionLoading.value = true
  try {
    const data = await request('/api/llm/plan-proposals/generate', {
      method: 'POST',
      body: JSON.stringify({}),
    })
    await loadProposals()
    await loadPlanGenerationState()
    selectedProposalId.value = String(data.id)
    setMessage(`已生成预案 #${data.id}`)
  } catch (err) {
    setError(err.message)
  } finally {
    actionLoading.value = false
  }
}

function openRejectModal() {
  rejectFeedback.value = selectedProposal.value?.raw_response?.rejection_feedback || ''
  rejectModalOpen.value = true
}

async function respondProposal(action, extraPayload = {}) {
  if (!selectedProposal.value) {
    return
  }
  actionLoading.value = true
  try {
    const data = await request(`/api/llm/plan-proposals/${selectedProposal.value.id}/${action}`, {
      method: 'POST',
      body: JSON.stringify(extraPayload),
    })
    proposals.value = proposals.value.map((item) => item.id === data.id ? data : item)
    await loadPlanGenerationState()
    setMessage(action === 'accept' ? '预案已接受' : '预案已拒绝')
  } catch (err) {
    setError(err.message)
  } finally {
    actionLoading.value = false
  }
}

async function submitRejectProposal() {
  const beforeMessage = message.value
  await respondProposal('reject', { feedback: rejectFeedback.value })
  if (message.value && message.value !== beforeMessage && !error.value) {
    rejectModalOpen.value = false
  }
}

async function generateWeeklySummary() {
  if (weeklySummaryMeta.value?.id) {
    applyWeeklySummary(weeklySummaryMeta.value, '本周周报已生成，未重复调用模型。')
    return
  }
  actionLoading.value = true
  try {
    const data = await request('/api/llm/weekly-summary', {
      method: 'POST',
      body: JSON.stringify({
        start_at: weeklyReportRange.value.start_at,
        end_at: weeklyReportRange.value.end_at,
        push_notify: false,
      }),
    })
    applyWeeklySummary(
      data,
      data.already_exists
        ? '本周周报已生成，未重复调用模型。'
        : '已生成本周周报',
    )
    await loadWeeklyReports()
  } catch (err) {
    setError(err.message)
  } finally {
    actionLoading.value = false
  }
}

watch(
  () => props.initialProposalId,
  (value) => {
    selectedProposalId.value = value ? String(value) : ''
  },
)

watch(
  () => props.initialView,
  (value) => {
    activeView.value = ['plans', 'goals', 'weekly'].includes(value) ? value : 'plans'
  },
)

watch(
  () => props.currentWeeklyGoals,
  (value) => {
    if (!weeklyGoals.value.length && Array.isArray(value)) {
      weeklyGoals.value = value
      if (!selectedWeeklyGoalId.value && value.length) {
        selectedWeeklyGoalId.value = String(value[0].id)
        applyWeeklyGoalToForm(value[0])
      }
    }
  },
)

watch(
  () => props.initialWeeklyReportId,
  (value) => {
    selectedWeeklyReportId.value = value ? String(value) : ''
  },
)

watch(activeView, (value) => {
  emit('view-change', value)
})

watch(selectedProposalId, (value) => {
  openExplanationKey.value = ''
  emit('proposal-change', value || '')
})

watch(selectedWeeklyReportId, (value) => {
  emit('weekly-report-change', value || '')
})

watch(selectedWeeklyGoalId, (value) => {
  const goal = weeklyGoals.value.find((item) => String(item.id) === String(value))
  applyWeeklyGoalToForm(goal || null)
})

onMounted(async () => {
  document.addEventListener('pointerdown', closeExplanationOnOutsideClick)
  loadProposals()
  loadPlanGenerationState()
  await loadUserPreferences()
  loadDailyCapacity()
  loadWeeklyGoals()
  loadWeeklySummary()
  loadWeeklyReports()
})

onBeforeUnmount(() => {
  document.removeEventListener('pointerdown', closeExplanationOnOutsideClick)
})
</script>

<template>
  <main class="settings-workspace planning-workspace">
    <AppRail
      rail-class="settings-rail"
      current-page="planning"
      @navigate-home="emit('back')"
      @open-today="emit('open-today')"
      @open-planning="loadProposals"
      @open-settings="emit('open-settings')"
      @logout="emit('logout')"
    />

    <AppMobileTopbar
      current-page="planning"
      :title="planningPageTitle"
      subtitle="智能分析"
      leading-label="任务"
      leading-icon="home-color"
      @leading-click="emit('back')"
      @navigate-home="emit('back')"
      @open-today="emit('open-today')"
      @open-planning="loadProposals"
      @open-settings="emit('open-settings')"
      @logout="emit('logout')"
    />

    <section class="settings-content-pane planning-content-pane">
      <section class="planning-hero">
        <div class="planning-hero-copy">
          <p class="settings-panel-label">智能分析</p>
          <h1>{{ planningPageTitle }}</h1>
        </div>
        <div class="planning-hero-meta">
          <span
            v-for="item in planningHeroStats"
            :key="`${activeView}-${item.label}`"
            class="planning-meta-pill"
            :title="item.hint"
          >
            <strong>{{ item.label }}</strong>
            <em>{{ item.value }}</em>
          </span>
        </div>
        <div class="planning-tab-switch">
          <button type="button" class="planning-tab-button" :class="{ active: activeView === 'plans' }" @click="activeView = 'plans'">{{ `${currentPlanningLabel}规划` }}</button>
          <button type="button" class="planning-tab-button" :class="{ active: activeView === 'goals' }" @click="activeView = 'goals'">周目标</button>
          <button type="button" class="planning-tab-button" :class="{ active: activeView === 'weekly' }" @click="activeView = 'weekly'">周报</button>
        </div>
      </section>

      <p v-if="message" class="feedback success slim">{{ message }}</p>
      <p v-if="error" class="feedback error slim">{{ error }}</p>

      <section v-if="activeView === 'plans'" class="planning-layout">
        <aside class="planning-sidebar">
          <article class="settings-panel planning-panel">
            <div class="settings-panel-head">
              <div>
                <p class="settings-panel-label">生成控制</p>
                <h2>{{ `${currentPlanningLabel}规划入口` }}</h2>
              </div>
            </div>
            <div class="planning-action-stack">
              <p class="planning-action-note">{{ planGenerationState.reason || '系统将根据收集箱新增任务和上一份预案状态判断是否允许生成。' }}</p>
              <button type="button" class="primary-button compact planning-generate-button" :disabled="actionLoading || !planGenerationState.can_generate" @click="generatePlanProposal">{{ `生成${currentPlanningLabel}规划` }}</button>
              <p class="settings-inline-note">仅当收集箱有新增任务，或上一份预案被拒绝后，才允许重新生成。</p>
            </div>
          </article>

          <article v-if="dailyCapacity" class="settings-panel planning-panel">
            <div class="settings-panel-head">
              <div>
                <p class="settings-panel-label">今日容量</p>
                <h2>容量摘要</h2>
                <div v-if="dailyCapacity?.date" class="capacity-date-nav">
                  <button type="button" class="capacity-nav-button" @click="shiftDailyCapacityDate(-1)">‹</button>
                  <small class="capacity-date-label">{{ formatCapacityDateLabel(dailyCapacity.date) }}</small>
                  <button type="button" class="capacity-nav-button" @click="shiftDailyCapacityDate(1)">›</button>
                </div>
              </div>
              <button type="button" class="ghost-button compact" @click="capacityDetailsOpen = !capacityDetailsOpen">
                {{ capacityDetailsOpen ? '隐藏详情' : '查看详情' }}
              </button>
            </div>
            <div class="planning-capacity-stack">
              <div class="planning-capacity-metrics">
                <span>总 {{ formatCapacityValue(dailyCapacity.total_capacity_minutes) }}</span>
                <span>占用 {{ formatCapacityValue(dailyCapacity.occupied_minutes) }}</span>
                <span>剩余 {{ formatCapacityValue(dailyCapacity.remaining_minutes) }}</span>
              </div>
              <div class="capacity-progress-head">
                <strong>容量使用 {{ formatCapacityUsage(dailyCapacity.usage_ratio) }}</strong>
                <span>深色表示已占用，浅色表示可用时间</span>
              </div>
              <div class="planning-bar-track compact">
                <div
                  class="planning-bar-fill"
                  :class="{ overload: dailyCapacity.has_overload }"
                  :style="getCapacityBarStyle(dailyCapacity.occupied_minutes, dailyCapacity.usage_ratio)"
                ></div>
                <button
                  v-if="capacityDetailsOpen"
                  v-for="marker in getDailyCapacityMarkers(dailyCapacity, props.allTasks)"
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
                    <small v-if="formatWallClockRange(marker.task.start_at, marker.task.due_date)">{{ formatWallClockRange(marker.task.start_at, marker.task.due_date) }}</small>
                    <small v-if="formatEstimatedDuration(marker.task.estimated_duration_minutes)">{{ formatEstimatedDuration(marker.task.estimated_duration_minutes) }}</small>
                  </span>
                </button>
              </div>
              <div v-if="capacityDetailsOpen" class="capacity-window-list">
                <article
                  v-for="segment in getCapacitySegments(dailyCapacity)"
                  :key="`${segment.kind}-${segment.start}-${segment.end}`"
                  class="capacity-segment-card"
                  :class="[{ open: isCapacitySegmentOpen(`${segment.kind}-${segment.start}-${segment.end}`) }, segment.kind]"
                >
                  <button
                    type="button"
                    class="capacity-segment-toggle"
                    @click="toggleCapacitySegment(`${segment.kind}-${segment.start}-${segment.end}`)"
                  >
                    <span class="capacity-window-head">
                      <strong>{{ segment.label }}</strong>
                      <em>{{ segment.start }} - {{ segment.end }}</em>
                      <span>{{ formatCapacityValue(segment.occupied_minutes) }}</span>
                    </span>
                    <span class="capacity-segment-caret">{{ isCapacitySegmentOpen(`${segment.kind}-${segment.start}-${segment.end}`) ? '−' : '+' }}</span>
                  </button>
                  <div v-if="isCapacitySegmentOpen(`${segment.kind}-${segment.start}-${segment.end}`)" class="capacity-segment-body">
                    <span class="capacity-window-track">
                      <span
                        class="capacity-window-fill"
                        :class="{ overload: segment.has_overload }"
                        :style="getCapacityBarStyle(segment.occupied_minutes, segment.usage_ratio, 8)"
                      ></span>
                    </span>
                  </div>
                </article>
              </div>
            </div>
          </article>

          <article class="settings-panel planning-panel">
            <div class="settings-panel-head">
              <div>
                <p class="settings-panel-label">预案列表</p>
                <h2>{{ `最近${currentPlanningLabel}规划` }}</h2>
              </div>
              <p v-if="loading" class="settings-inline-note">加载中...</p>
            </div>
            <div class="planning-proposal-list">
              <button
                v-for="proposal in proposals"
                :key="proposal.id"
                type="button"
                class="planning-proposal-card"
                :class="{ active: String(proposal.id) === String(selectedProposalId) }"
                @click="selectedProposalId = String(proposal.id)"
              >
                <strong>{{ proposal.title }}</strong>
                <span>{{ proposal.status }}</span>
                <small>{{ formatWallClockRange(proposal.window_start_at, proposal.window_end_at) }}</small>
                <small>{{ formatTokenText(proposal) }}</small>
                <small
                  v-if="proposal.raw_response?.rejection_feedback"
                  class="planning-history-feedback"
                >
                  反馈：{{ proposal.raw_response.rejection_feedback }}
                </small>
              </button>
              <p v-if="!proposals.length" class="settings-inline-note">暂无预案</p>
            </div>
          </article>
        </aside>

        <section class="planning-main">
          <article class="settings-panel planning-panel planning-preview-panel">
            <div class="planning-preview-head">
              <div>
                <p class="settings-panel-label">{{ `${getPlanningHorizonLabel(getProposalDayCount(selectedProposal))}视图` }}</p>
                <h2>{{ selectedProposal?.title || '选择一个预案' }}</h2>
                <p v-if="selectedProposal?.summary" class="planning-summary-note">{{ selectedProposal.summary }}</p>
                <p
                  v-if="selectedProposal?.raw_response?.rejection_feedback"
                  class="planning-feedback-note"
                >
                  最近一次拒绝反馈：{{ selectedProposal.raw_response.rejection_feedback }}
                </p>
                <p
                  v-if="selectedProposal?.raw_response?.deferred_task_count"
                  class="planning-feedback-note"
                >
                  本周期暂缓安排 {{ selectedProposal.raw_response.deferred_task_count }} 项任务。
                </p>
                <p
                  v-if="selectedProposalCapacityWarnings.length"
                  class="planning-capacity-warning"
                >
                  容量风险：{{ selectedProposalCapacityWarnings.join('；') }}
                </p>
              </div>
              <div v-if="selectedProposal" class="planning-response-actions">
                <button type="button" class="primary-button compact" :disabled="actionLoading || selectedProposal.status !== 'pending'" @click="respondProposal('accept')">接受</button>
                <button type="button" class="ghost-button compact" :disabled="actionLoading || selectedProposal.status !== 'pending'" @click="respondProposal('reject')">拒绝</button>
                <button type="button" class="ghost-button compact" :disabled="actionLoading" @click="openRejectModal">反馈调整</button>
              </div>
            </div>

            <section v-if="selectedProposal" class="planning-execution-first">
              <div class="planning-execution-summary">
                <article
                  v-for="card in selectedProposalExecutionStats"
                  :key="`proposal-stat-${card.label}`"
                  class="planning-quality-card"
                >
                  <span class="planning-quality-label">{{ card.label }}</span>
                  <strong class="planning-quality-value">{{ card.value }}</strong>
                  <small class="planning-quality-hint">{{ card.hint }}</small>
                </article>
              </div>
              <div class="planning-change-preview">
                <div class="planning-change-preview-head">
                  <p class="settings-panel-label">变更预览</p>
                  <span>{{ selectedProposalChangePreview.length }} 项待应用</span>
                </div>
                <div v-if="selectedProposalChangePreview.length" class="planning-change-preview-list">
                  <article
                    v-for="item in selectedProposalChangePreview"
                    :key="item.key"
                    class="planning-change-row"
                  >
                    <strong>{{ item.title }}</strong>
                    <span>{{ item.time }}</span>
                    <small>{{ item.listName }}</small>
                    <small v-if="item.reasoning">{{ item.reasoning }}</small>
                  </article>
                </div>
                <p v-else class="settings-inline-note">当前没有可应用变更。</p>
              </div>
            </section>

            <div v-if="selectedProposal" class="planning-three-day-grid">
              <section v-for="day in proposalDays" :key="day.key" class="planning-day-column">
                <header class="planning-day-head">
                  <strong>{{ day.label }}</strong>
                </header>
                <div class="planning-day-body">
                  <article
                    v-for="item in proposalAgenda[day.key] || []"
                    :key="item.id"
                    class="planning-task-card"
                    :class="item.tone"
                  >
                    <div class="planning-task-topline">
                      <strong>{{ item.title }}</strong>
                      <div class="planning-task-chip-row">
                        <span :class="['planning-task-badge', item.source_kind]">{{ item.source_kind === 'fixed' ? '固定任务' : 'AI 规划' }}</span>
                        <span
                          v-if="item.source_kind === 'ai' && item.reasoning"
                          class="planning-explanation-wrap"
                        >
                          <button
                            type="button"
                            class="planning-explain-button"
                            :class="{ active: isExplanationOpen(item.id) }"
                            @click.stop="toggleExplanation(item.id)"
                          >?</button>
                          <div
                            v-if="isExplanationOpen(item.id)"
                            class="planning-explanation-popover"
                          >
                            {{ item.reasoning }}
                          </div>
                        </span>
                        <span
                          v-if="item.source_kind !== 'fixed'"
                          :class="['planning-task-badge', 'status', item.status === '待确认' ? 'pending' : item.status === '已接受' ? 'accepted' : item.status === '已拒绝' ? 'rejected' : 'fixed']"
                        >
                          {{ item.status }}
                        </span>
                      </div>
                    </div>
                    <p>{{ formatWallClockRange(item.start_at, item.due_date) }}</p>
                    <div class="planning-task-meta-row">
                      <span class="planning-meta-chip list">{{ item.list_name }}</span>
                      <span :class="['planning-meta-chip', 'priority', String(item.priority || 'medium').toLowerCase()]">{{ item.priority || 'medium' }}</span>
                      <span v-if="formatEstimatedDuration(item.estimated_duration_minutes)" class="planning-meta-chip duration">{{ formatEstimatedDuration(item.estimated_duration_minutes) }}</span>
                      <span v-if="item.needs_reminder" class="planning-meta-chip reminder">需要提醒</span>
                    </div>
                  </article>
                  <p v-if="!(proposalAgenda[day.key] || []).length" class="planning-day-empty">暂无安排</p>
                </div>
              </section>
            </div>
            <section v-if="selectedProposal && deferredTasks.length" class="planning-deferred-panel">
              <div class="settings-panel-head">
                <div>
                  <p class="settings-panel-label">后续周期</p>
                  <h3>暂缓安排任务</h3>
                </div>
              </div>
              <div class="planning-proposal-list">
                <article v-for="task in deferredTasks" :key="task.id" class="planning-proposal-card">
                  <div class="planning-task-topline">
                    <strong>{{ task.title }}</strong>
                    <span
                      v-if="task.reasoning"
                      class="planning-explanation-wrap"
                    >
                      <button
                        type="button"
                        class="planning-explain-button"
                        :class="{ active: isExplanationOpen(`deferred-${task.id}`) }"
                        @click.stop="toggleExplanation(`deferred-${task.id}`)"
                      >?</button>
                      <div
                        v-if="isExplanationOpen(`deferred-${task.id}`)"
                        class="planning-explanation-popover"
                      >
                        {{ task.reasoning }}
                      </div>
                    </span>
                  </div>
                  <span>{{ task.description || '当前窗口未安排，留待后续周期处理' }}</span>
                  <small v-if="formatEstimatedDuration(task.estimated_duration_minutes)">{{ formatEstimatedDuration(task.estimated_duration_minutes) }}</small>
                  <small>{{ task.priority || 'medium' }}</small>
                </article>
              </div>
            </section>
            <p v-else class="planning-empty-state">{{ `从左侧选择一个预案即可预览${currentPlanningLabel}安排。` }}</p>
          </article>
        </section>
      </section>

      <section v-else-if="activeView === 'goals'" class="planning-goals-stack">
        <article class="settings-panel planning-panel planning-goal-composer">
          <div class="planning-goal-composer-head">
            <div class="planning-goal-composer-title">
              <span class="planning-goal-icon-shell">
                <AppIcon name="goal-color" :size="26" :stroke-width="1.7" />
              </span>
              <div>
              <p class="settings-panel-label">当前周</p>
              <h2>周目标</h2>
              </div>
            </div>
            <small class="planning-summary-note">
              {{ weeklyGoalWindow.week_start_date ? `${weeklyGoalWindow.week_start_date} - ${weeklyGoalWindow.week_end_date}` : '默认按当前周管理目标' }}
            </small>
          </div>
          <div class="planning-goal-composer-row">
            <input v-model="newWeeklyGoalTitle" type="text" placeholder="新增周目标，例如：完成周目标层一期并演示" />
            <button type="button" class="primary-button compact planning-goal-create-button" :disabled="actionLoading" @click="createWeeklyGoal">创建</button>
          </div>
          <p class="settings-inline-note">任务详情页、快速捕获和 Today 详情里都可以把任务绑定到某个周目标。</p>
        </article>

        <div class="planning-goal-list">
          <article
            v-for="goal in weeklyGoals"
            :key="goal.id"
            class="settings-panel planning-panel planning-goal-card"
            :class="{ active: String(goal.id) === String(selectedWeeklyGoalId) }"
            @click="selectedWeeklyGoalId = String(goal.id)"
          >
            <div class="planning-goal-card-head">
              <div class="planning-goal-title-row">
                <span class="planning-goal-card-icon">
                  <AppIcon name="goal-color" :size="22" :stroke-width="1.7" />
                </span>
                <div class="planning-goal-title-block">
                  <h3>{{ goal.title }}</h3>
                  <p v-if="goal.description">{{ goal.description }}</p>
                </div>
              </div>
              <div class="planning-goal-card-actions-row">
                <div class="planning-goal-meta">
                  <span class="quick-capture-summary-chip">{{ getGoalStatusLabel(goal.status) }}</span>
                  <span class="quick-capture-summary-chip">{{ goal.completed_task_count || 0 }} / {{ goal.task_count || 0 }}</span>
                </div>
                <div class="planning-goal-menu-wrap">
                  <button
                    type="button"
                    class="planning-goal-menu-trigger"
                    :class="{ active: openGoalMenuId === String(goal.id) }"
                    aria-label="周目标操作"
                    @click.stop="toggleGoalMenu(goal.id)"
                  >
                    ⋯
                  </button>
                  <div v-if="openGoalMenuId === String(goal.id)" class="planning-goal-menu">
                    <button type="button" @click.stop="openGoalEdit(goal)">修改目标</button>
                    <button type="button" class="danger" @click.stop="openDeleteGoalConfirm(goal)">删除目标</button>
                  </div>
                </div>
              </div>
            </div>

            <div class="planning-goal-stats">
              <span class="planning-goal-stat">
                <strong>{{ goal.task_count || 0 }}</strong>
                <em>关联任务</em>
              </span>
              <span class="planning-goal-stat">
                <strong>{{ goal.completed_task_count || 0 }}</strong>
                <em>已完成</em>
              </span>
              <span class="planning-goal-stat">
                <strong>{{ formatPercent(goal.completion_rate) }}</strong>
                <em>完成率</em>
              </span>
              <span class="planning-goal-stat">
                <strong>{{ weeklyGoalWindow.week_start_date || goal.week_start_date }}</strong>
                <em>周起始</em>
              </span>
            </div>

            <div v-if="(goal.tasks || []).length" class="planning-goal-task-list">
              <button
                v-for="task in goal.tasks"
                :key="`goal-task-${goal.id}-${task.id}`"
                type="button"
                class="planning-goal-task-card"
                @click.stop="openGoalTaskPreview(task)"
              >
                <div class="planning-goal-task-card-main">
                  <strong><span class="task-id-inline">{{ getTaskIdLabel(task) }}</span>{{ task.title }}</strong>
                  <p>{{ task.description || '未填写描述' }}</p>
                </div>
                <div class="planning-goal-task-card-meta">
                  <span v-if="task.list_name" class="meta-badge list-meta-badge">{{ task.list_name }}</span>
                  <span class="meta-badge">
                    {{ getPlanningPriorityMeta(task.priority).icon }} {{ getPlanningPriorityMeta(task.priority).label }}
                  </span>
                  <span class="meta-badge" :class="`meta-status-${getPlanningTaskStatusMeta(task.status).tone}`">
                    {{ getPlanningTaskStatusMeta(task.status).icon }} {{ getPlanningTaskStatusMeta(task.status).label }}
                  </span>
                  <span v-if="task.recurrence_rule" class="meta-badge repeat-meta-badge">{{ task.recurrence_rule }}</span>
                  <span v-if="formatWallClockRange(task.start_at, task.due_date)" class="meta-badge time-meta-badge">{{ formatWallClockRange(task.start_at, task.due_date) }}</span>
                  <span v-if="formatEstimatedDuration(task.estimated_duration_minutes)" class="meta-badge duration-meta-badge">{{ formatEstimatedDuration(task.estimated_duration_minutes) }}</span>
                  <span v-if="(task.tags || []).length" class="meta-badge"># {{ task.tags.join(' / ') }}</span>
                </div>
              </button>
            </div>
            <p v-else class="settings-inline-note">暂无关联任务</p>
          </article>
          <p v-if="!weeklyGoals.length" class="planning-empty-state">当前周还没有目标，先在上方输入一条即可。</p>
        </div>
      </section>

      <section v-else class="planning-layout planning-layout-weekly">
        <aside class="planning-sidebar">
          <article class="settings-panel planning-panel">
            <div class="settings-panel-head">
              <div>
                <p class="settings-panel-label">生成控制</p>
                <h2>本周周报入口</h2>
              </div>
            </div>
            <div class="planning-action-stack">
              <p class="planning-action-note">
                {{ weeklySummaryMeta?.id ? '本周周报已经生成过，再次点击不会重复调用模型。' : '当前周报尚未生成，可以在这里触发一次总结。' }}
              </p>
              <button type="button" class="primary-button compact planning-generate-button" :disabled="actionLoading || Boolean(weeklySummaryMeta?.id)" @click="generateWeeklySummary">
                {{ weeklySummaryMeta?.id ? '本周周报已生成' : '生成本周周报' }}
              </button>
              <button v-if="weeklySummaryMeta?.id" type="button" class="ghost-button compact" :disabled="actionLoading" @click="applyWeeklySummary(weeklySummaryMeta)">查看已生成周报</button>
            </div>
          </article>

          <article class="settings-panel planning-panel">
            <div class="settings-panel-head">
              <div>
                <p class="settings-panel-label">历史周报</p>
                <h2>周报记录</h2>
              </div>
            </div>
            <div class="planning-proposal-list">
              <button
                v-for="report in weeklyReports"
                :key="report.id"
                type="button"
                class="planning-proposal-card"
                :class="{ active: String(report.id) === String(selectedWeeklyReportId) }"
                @click="applyWeeklySummary(report)"
              >
                <strong>{{ formatDateTimeShort(report.start_at) }} - {{ formatDateTimeShort(report.end_at) }}</strong>
                <span>任务 {{ report.task_count }}</span>
                <small>{{ formatTokenText(report) }}</small>
              </button>
              <p v-if="!weeklyReports.length" class="settings-inline-note">暂无周报历史</p>
            </div>
          </article>
        </aside>

        <section class="planning-main">
          <article class="settings-panel planning-panel planning-preview-panel">
            <div class="planning-preview-head">
              <div>
                <p class="settings-panel-label">周报预览</p>
                <h2>{{ selectedWeeklyReport?.id ? '本周周报' : '尚未生成本周周报' }}</h2>
                <p class="planning-summary-note">
                  {{ selectedWeeklyReport?.id ? `生成于 ${formatDateTimeShort(selectedWeeklyReport.created_at)} · ${formatTokenText(selectedWeeklyReport)}` : '生成后会直接在当前页面展示 HTML 版周报。' }}
                </p>
              </div>
            </div>
            <div v-if="selectedWeeklyReport?.id" class="planning-summary-preview-card">
              <div class="planning-quality-grid">
                <article
                  v-for="card in selectedWeeklyQualityCards"
                  :key="card.label"
                  class="planning-quality-card"
                >
                  <span class="planning-quality-label">{{ card.label }}</span>
                  <strong class="planning-quality-value">{{ card.value }}</strong>
                  <small class="planning-quality-hint">{{ card.hint }}</small>
                </article>
              </div>
              <div class="planning-summary-richtext" v-html="renderMarkdown(selectedWeeklyReport.summary)"></div>
            </div>
            <p v-else class="planning-empty-state">当前周没有已保存的周报，点击左侧按钮即可生成。</p>
          </article>
        </section>
      </section>

      <div v-if="rejectModalOpen" class="modal-mask" @click.self="rejectModalOpen = false">
        <div class="modal-panel planning-reject-modal">
          <div class="settings-panel-head">
            <div>
              <p class="settings-panel-label">拒绝预案</p>
              <h2>反馈调整方向</h2>
            </div>
            <button type="button" class="ghost-button compact" @click="rejectModalOpen = false">关闭</button>
          </div>
          <p class="planning-action-note">{{ `这份反馈会保存下来，下一次重新生成${currentPlanningLabel}规划时会一并传给模型，帮助它调整节奏、时段和拆分方式。` }}</p>
          <textarea v-model="rejectFeedback" class="planning-feedback-input" rows="5" placeholder="例如：上午不要排学习任务；任务块控制在 2 小时内；周二下午留给会议和沟通。"></textarea>
          <div class="planning-response-actions">
            <button type="button" class="ghost-button compact" :disabled="actionLoading" @click="rejectModalOpen = false">取消</button>
            <button type="button" class="primary-button compact" :disabled="actionLoading || selectedProposal?.status !== 'pending'" @click="submitRejectProposal">提交反馈并拒绝</button>
          </div>
        </div>
      </div>

      <div v-if="goalEditModalOpen && selectedWeeklyGoal" class="modal-mask" @click.self="closeGoalEditModal">
        <div class="modal-panel planning-goal-action-modal">
          <div class="modal-head">
            <div>
              <p class="settings-panel-label">周目标操作</p>
              <h2>修改目标</h2>
            </div>
            <button type="button" class="ghost-button compact" @click="closeGoalEditModal">关闭</button>
          </div>
          <div class="planning-goal-modal-body">
            <label class="field-block full">
              <span>目标标题</span>
              <input v-model="weeklyGoalForm.title" type="text" placeholder="例如：完成周目标层一期并演示" />
            </label>
            <label class="field-block full">
              <span>补充说明</span>
              <textarea v-model="weeklyGoalForm.description" rows="3" placeholder="补充这周为什么做、做到什么程度算完成"></textarea>
            </label>
            <label class="field-block full">
              <span>目标状态</span>
              <select v-model="weeklyGoalForm.status" class="planning-goal-status-select">
                <option value="active">进行中</option>
                <option value="completed">已完成</option>
                <option value="archived">已归档</option>
              </select>
            </label>
          </div>
          <div class="planning-response-actions">
            <button type="button" class="ghost-button compact" :disabled="actionLoading" @click="closeGoalEditModal">取消</button>
            <button type="button" class="primary-button compact" :disabled="actionLoading" @click="updateWeeklyGoal">保存修改</button>
          </div>
        </div>
      </div>

      <div v-if="deleteGoalConfirmOpen && selectedWeeklyGoal" class="modal-mask" @click.self="closeDeleteGoalConfirm">
        <div class="modal-panel planning-goal-confirm-modal">
          <div class="modal-head">
            <div>
              <p class="settings-panel-label">周目标操作</p>
              <h2>确认删除</h2>
            </div>
            <button type="button" class="ghost-button compact" @click="closeDeleteGoalConfirm">关闭</button>
          </div>
          <div class="planning-goal-confirm-body">
            <span class="planning-goal-confirm-icon">
              <AppIcon name="goal-color" :size="26" :stroke-width="1.7" />
            </span>
            <div>
              <strong>{{ selectedWeeklyGoal.title }}</strong>
              <p>删除后，这个目标会从当前周移除，已关联任务将失去目标归属。</p>
            </div>
          </div>
          <div class="planning-response-actions">
            <button type="button" class="ghost-button compact" :disabled="actionLoading" @click="closeDeleteGoalConfirm">取消</button>
            <button type="button" class="danger-button compact" :disabled="actionLoading" @click="deleteWeeklyGoal">确认删除</button>
          </div>
        </div>
      </div>

      <div v-if="previewGoalTask" class="modal-mask" @click.self="closeGoalTaskPreview">
        <div class="modal-panel quick-capture-modal planning-task-preview-modal">
          <div class="modal-head">
            <div>
              <p class="settings-panel-label">目标关联任务</p>
              <h2>查看 {{ getTaskIdLabel(previewGoalTask) }} 任务</h2>
            </div>
            <button type="button" class="ghost-button compact" @click="closeGoalTaskPreview">关闭</button>
          </div>

          <div class="modal-grid single-column-grid quick-capture-grid today-preview-shell">
            <section class="quick-capture-panel today-preview-card">
              <div class="quick-capture-core-grid today-preview-grid">
                <label class="field-block full">
                  <span>标题</span>
                  <input v-model="previewGoalTaskForm.title" type="text" placeholder="任务标题" />
                </label>
                <div class="field-block full today-preview-tool-block">
                  <div class="composer-tools quick-capture-tools today-preview-tools" role="tablist" aria-label="任务元数据编辑">
                    <button type="button" class="tool-chip" :class="{ active: goalTaskPreviewOpenPanel === 'list' || previewGoalTaskForm.list_id }" @click="toggleGoalTaskPreviewPanel('list')"><span>☰</span> 清单</button>
                    <button type="button" class="tool-chip" :class="{ active: goalTaskPreviewOpenPanel === 'priority' || previewGoalTaskForm.priority }" @click="toggleGoalTaskPreviewPanel('priority')"><span>⚑</span> 优先级</button>
                    <button type="button" class="tool-chip" :class="{ active: goalTaskPreviewOpenPanel === 'schedule' || previewGoalTaskForm.start_at || previewGoalTaskForm.due_date }" @click="toggleGoalTaskPreviewPanel('schedule')"><span class="tool-chip-mark">时</span> 时间</button>
                    <button type="button" class="tool-chip" :class="{ active: goalTaskPreviewOpenPanel === 'duration' || previewGoalTaskForm.estimated_duration_minutes }" @click="toggleGoalTaskPreviewPanel('duration')"><span class="tool-chip-mark">长</span> 时长</button>
                    <button type="button" class="tool-chip" :class="{ active: goalTaskPreviewOpenPanel === 'goal' || previewGoalTaskForm.weekly_goal_id }" @click="toggleGoalTaskPreviewPanel('goal')"><span class="tool-chip-mark">目</span> 周目标</button>
                    <button type="button" class="tool-chip" :class="{ active: goalTaskPreviewOpenPanel === 'status' || previewGoalTaskForm.status }" @click="toggleGoalTaskPreviewPanel('status')"><span>◔</span> 状态</button>
                    <button type="button" class="tool-chip" :class="{ active: goalTaskPreviewOpenPanel === 'tags' || previewGoalTaskForm.tags_text }" @click="toggleGoalTaskPreviewPanel('tags')"><span>#</span> 标签</button>
                    <button type="button" class="tool-chip" :class="{ active: goalTaskPreviewOpenPanel === 'notes' || previewGoalTaskForm.description }" @click="toggleGoalTaskPreviewPanel('notes')"><span class="tool-chip-mark">记</span> 备注</button>
                  </div>
                </div>
              </div>
              <div class="quick-capture-summary planning-task-preview-summary">
                <span v-if="previewGoalTask.list_name" class="quick-capture-summary-chip">清单 {{ previewGoalTask.list_name }}</span>
                <span class="quick-capture-summary-chip">{{ getPlanningPriorityMeta(previewGoalTaskForm.priority).icon }} {{ getPlanningPriorityMeta(previewGoalTaskForm.priority).label }}优先级</span>
                <span class="quick-capture-summary-chip">{{ getPlanningTaskStatusMeta(previewGoalTaskForm.status).icon }} {{ getPlanningTaskStatusMeta(previewGoalTaskForm.status).label }}</span>
                <span v-if="previewGoalTaskForm.weekly_goal_id" class="quick-capture-summary-chip">已关联周目标</span>
              </div>
            </section>

            <section v-if="goalTaskPreviewOpenPanel" class="quick-capture-panel today-preview-card">
              <template v-if="goalTaskPreviewOpenPanel === 'list'">
                <label class="field-block full">
                  <span>清单</span>
                  <select v-model="previewGoalTaskForm.list_id">
                    <option disabled value="">请选择清单</option>
                    <option v-for="list in lists" :key="`goal-preview-list-${list.id}`" :value="String(list.id)">{{ list.name }}</option>
                  </select>
                </label>
              </template>
              <template v-else-if="goalTaskPreviewOpenPanel === 'priority'">
                <label class="field-block full">
                  <span>优先级</span>
                  <select v-model="previewGoalTaskForm.priority" class="priority-select" :class="getPrioritySelectClass(previewGoalTaskForm.priority)">
                    <option value="high">high</option>
                    <option value="medium">medium</option>
                    <option value="low">low</option>
                  </select>
                </label>
              </template>
              <template v-else-if="goalTaskPreviewOpenPanel === 'schedule'">
                <div class="schedule-row">
                  <label class="mini-field schedule-mini-field"><span>开始</span><input v-model="previewGoalTaskForm.start_at" type="datetime-local" /></label>
                  <label class="mini-field schedule-mini-field"><span>截止</span><input v-model="previewGoalTaskForm.due_date" type="datetime-local" /></label>
                </div>
              </template>
              <template v-else-if="goalTaskPreviewOpenPanel === 'duration'">
                <div class="schedule-row">
                  <label class="mini-field schedule-mini-field"><span>预计时长</span><input v-model="previewGoalTaskForm.estimated_duration_minutes" type="number" min="5" step="5" placeholder="分钟" /></label>
                </div>
              </template>
              <template v-else-if="goalTaskPreviewOpenPanel === 'goal'">
                <label class="field-block full">
                  <span>周目标</span>
                  <select v-model="previewGoalTaskForm.weekly_goal_id">
                    <option value="">暂不关联</option>
                    <option v-for="goal in weeklyGoals" :key="`goal-preview-goal-${goal.id}`" :value="String(goal.id)">{{ goal.title }}</option>
                  </select>
                </label>
              </template>
              <template v-else-if="goalTaskPreviewOpenPanel === 'status'">
                <label class="field-block full">
                  <span>状态</span>
                  <select v-model="previewGoalTaskForm.status">
                    <option value="pending">待处理</option>
                    <option value="not_started">未开始</option>
                    <option value="in_progress">进行中</option>
                    <option value="overdue">已逾期</option>
                    <option value="completed">已完成</option>
                  </select>
                </label>
              </template>
              <template v-else-if="goalTaskPreviewOpenPanel === 'tags'">
                <label class="field-block full">
                  <span>标签</span>
                  <input v-model="previewGoalTaskForm.tags_text" type="text" placeholder="#work #meeting 或 work, meeting" />
                </label>
              </template>
              <template v-else-if="goalTaskPreviewOpenPanel === 'notes'">
                <label class="field-block full">
                  <span>备注</span>
                  <textarea v-model="previewGoalTaskForm.description" rows="3" placeholder="补充说明，可选"></textarea>
                </label>
              </template>
            </section>

            <section class="today-preview-footer">
              <div class="today-preview-footer-meta planning-task-preview-footer-meta">
                <span class="quick-capture-summary-chip">创建 {{ formatDateOnly(previewGoalTask.created_at) }}</span>
                <span class="quick-capture-summary-chip">更新 {{ formatDateOnly(previewGoalTask.updated_at) }}</span>
                <span class="quick-capture-summary-chip">{{ previewGoalTask.notify_enabled ? `提醒 ${previewGoalTask.notify_offset_minutes || 0} 分钟前` : '未开启提醒' }}</span>
              </div>
              <div class="today-preview-footer-groups">
                <div class="today-preview-footer-actions today-preview-footer-actions-left"></div>
                <div class="today-preview-footer-actions today-preview-footer-actions-right">
                  <button type="button" class="ghost-button compact" @click="closeGoalTaskPreview">取消</button>
                  <button type="button" class="ghost-button compact" :disabled="actionLoading" @click="saveGoalTaskPreview">保存修改</button>
                </div>
              </div>
            </section>
          </div>
        </div>
      </div>
    </section>
  </main>
</template>
