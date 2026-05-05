<script setup>
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import AppIcon from './AppIcon.vue'
import AppRail from './AppRail.vue'
import AppMobileTopbar from './AppMobileTopbar.vue'
import {
  addDaysToDateTime,
  addMinutesToDateTime,
  buildWallClockDate,
  formatWallClockDate,
  formatWallClockRange,
  getDayOffset,
  getTaskRangeForDay,
  parseDateParts,
} from '../utils/calendarDateTime.js'
import {
  getStartOfWeek,
  getWeekStartDayLabel,
  getWorkdayLabelText,
  getWeekendLabelText,
  normalizeWeekStartDay,
} from '../utils/weekStart.js'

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
  listGroups: {
    type: Array,
    default: () => [],
  },
  lists: {
    type: Array,
    required: true,
  },
  tasks: {
    type: Array,
    required: true,
  },
  allTasks: {
    type: Array,
    required: true,
  },
  notifyConfigs: {
    type: Array,
    default: () => [],
  },
  tags: {
    type: Array,
    default: () => [],
  },
  weeklyGoals: {
    type: Array,
    default: () => [],
  },
  selectedListId: {
    type: String,
    default: '',
  },
  selectedGroupId: {
    type: String,
    default: '',
  },
  selectedTaskId: {
    type: [String, Number, null],
    default: null,
  },
  selectedTag: {
    type: String,
    default: '',
  },
  showCompleted: {
    type: Boolean,
    default: false,
  },
  taskStats: {
    type: Object,
    default: () => ({}),
  },
  hasMoreTasks: {
    type: Boolean,
    default: false,
  },
  loadingMoreTasks: {
    type: Boolean,
    default: false,
  },
  initialView: {
    type: String,
    default: 'list',
  },
  initialCalendarMode: {
    type: String,
    default: 'log',
  },
  taskForm: {
    type: Object,
    required: true,
  },
  loading: {
    type: Boolean,
    required: true,
  },
  message: {
    type: String,
    default: '',
  },
  error: {
    type: String,
    default: '',
  },
})

const emit = defineEmits([
  'select-list-group',
  'select-list',
  'select-tag',
  'select-completed',
  'select-task',
  'create-list-group',
  'update-list-group',
  'delete-list-group',
  'create-list',
  'update-list',
  'delete-list',
  'create-task',
  'create-advanced-task',
  'toggle-task',
  'toggle-pin-task',
  'delete-task',
  'update-task',
  'postpone-task',
  'move-task',
  'close-task-detail',
  'open-today',
  'open-planning',
  'open-settings',
  'logout',
  'view-change',
  'calendar-mode-change',
  'load-more-tasks',
])

const currentView = ref(['list', 'quadrant', 'calendar'].includes(props.initialView) ? props.initialView : 'list')
const calendarMode = ref(['log', 'month', 'week', 'three-day', 'day'].includes(props.initialCalendarMode) ? props.initialCalendarMode : 'log')
const calendarAnchor = ref(new Date())
const advancedModalOpen = ref(false)
const sidebarWidth = ref(210)
const detailWidth = ref(300)
const activeResize = ref(null)
const openQuickPanel = ref('')
const openNotifyDropdown = ref('')
const openGroupMenuId = ref(null)
const openListMenuId = ref(null)
const openTaskMenuId = ref(null)
const mobileSidebarOpen = ref(false)
const mobileDetailDragY = ref(0)
const mobileDetailDrag = reactive({
  active: false,
  pointerId: null,
  startY: 0,
})
const mobileDetailSections = reactive({
  summary: true,
  basics: true,
  schedule: true,
  tags: false,
})
const mobileSidebarExpanded = ref(false)
const sidebarTagsExpanded = ref(false)
const mobileSidebarDragY = ref(0)
const mobileSidebarDrag = reactive({
  active: false,
  pointerId: null,
  startY: 0,
  moved: false,
  suppressClickUntil: 0,
})
const mobileRowSwipe = reactive({
  activeTaskId: null,
  pointerId: null,
  startX: 0,
  offsetX: 0,
  dragging: false,
  suppressClickUntil: 0,
})
const collapsedGroupIds = ref([])
const groupCreatePopoverOpen = ref(false)
const groupCreateName = ref('')
const listCreateModalOpen = ref(false)
const listCreateName = ref('')
const listCreateGroupId = ref(null)
const listMoveModalOpen = ref(false)
const listMoveTargetId = ref('')
const listMoveSourceId = ref(null)
const calendarLoading = ref(false)
const calendarData = ref(null)
const weekStartDay = ref('monday')
const dailyCapacity = ref(null)
const openCapacityMarkerKey = ref('')
const openCapacitySegmentKey = ref('')
const capacityDetailsOpen = ref(false)
const draggedCalendarTask = ref(null)
const suppressTaskOpenUntil = ref(0)
const timeAxisDrag = reactive({
  active: false,
  hasMoved: false,
  mode: 'move',
  taskId: null,
  dayKey: '',
  sourceDayKey: '',
  pointerId: null,
  pendingTaskId: null,
  pendingDayKey: '',
  pendingMode: 'move',
  startY: 0,
  startX: 0,
  originalTop: 0,
  currentTop: 0,
  height: 0,
  currentHeight: 0,
  width: '100%',
  left: '0px',
  minuteOffset: 0,
  edgeMinuteOffset: 0,
})
const calendarTaskModalOpen = ref(false)
const loadMoreSentinel = ref(null)
let loadMoreObserver = null
const calendarTaskForm = reactive({
  title: '',
  start_at: '',
  due_date: '',
})
const renameModalOpen = ref(false)
const renameModalTitle = ref('')
const renameModalValue = ref('')
const renameTarget = ref({ type: '', id: null, original: '' })
const confirmModalOpen = ref(false)
const confirmModalTitle = ref('')
const confirmModalMessage = ref('')
const confirmAction = ref(null)
const noticeModalOpen = ref(false)
const noticeModalTitle = ref('')
const noticeModalMessage = ref('')
const dragOverQuadrant = ref('')
const completingTaskIds = ref([])
const postponeModalOpen = ref(false)
const postponeTaskId = ref(null)
const postponeDueDate = ref('')
const reopenModalOpen = ref(false)
const reopenTaskId = ref(null)
const reopenDueDate = ref('')
const moveModalOpen = ref(false)
const moveTaskId = ref(null)
const moveTargetListId = ref('')
const quickTagInput = ref('')
const detailTagInput = ref('')
const advancedForm = reactive({
  title: '',
  description: '',
  priority: 'medium',
  estimated_duration_minutes: '',
  weekly_goal_id: '',
  start_at: '',
  due_date: '',
  reminder_at: '',
  auto_complete_on_overdue: false,
  tags_text: '',
  notify_enabled: false,
  notify_offset_minutes: 30,
  notify_channels: [],
  recurrence_rule: '',
  recurrence_interval: 1,
  recurrence_days_text: '',
  recurrence_end_at: '',
})
const detailForm = reactive({
  title: '',
  description: '',
  priority: 'medium',
  estimated_duration_minutes: '',
  weekly_goal_id: '',
  tags: [],
  start_at: '',
  due_date: '',
  auto_complete_on_overdue: false,
  notify_enabled: false,
  notify_offset_minutes: 15,
  notify_channels: [],
  recurrence_rule: '',
  recurrence_interval: 1,
  recurrence_end_at: '',
  recurrence_days_text: '',
})
const detailAutoSave = reactive({
  isSyncing: false,
  lastSnapshot: '',
  timer: null,
  feedbackVisible: false,
  feedbackTimer: null,
})
const searchFilters = reactive({
  keyword: '',
  listId: '',
  tag: '',
  dateFrom: '',
  dateTo: '',
  priority: '',
  status: '',
})
const metadataSearchOpen = ref(false)

const quadrantMeta = {
  high: { title: '高优先级', tone: 'high' },
  medium: { title: '中优先级', tone: 'medium' },
  low: { title: '低优先级', tone: 'low' },
}

const priorityOptions = [
  { value: 'high', label: '高', icon: '🔴' },
  { value: 'medium', label: '中', icon: '🟡' },
  { value: 'low', label: '低', icon: '🟢' },
]

const recurrenceOptions = [
  { value: '', label: '不重复', icon: '·' },
  { value: 'daily', label: '每天', icon: '日' },
  { value: 'weekly', label: '每周', icon: '周' },
  { value: 'weekdays', label: '工作日', icon: '工' },
  { value: 'monthly', label: '每月', icon: '月' },
]

const reminderPresets = [
  { label: '准时', minutes: 0 },
  { label: '提前 15 分钟', minutes: 15 },
  { label: '提前 30 分钟', minutes: 30 },
  { label: '提前 1 小时', minutes: 60 },
]

const calendarModeOptions = [
  { value: 'log', label: '日志' },
  { value: 'month', label: '月' },
  { value: 'week', label: '周' },
  { value: 'three-day', label: '三日' },
  { value: 'day', label: '日' },
]

const taskStatusMeta = {
  pending: { label: '待办', icon: '○', tone: 'pending' },
  not_started: { label: '未开始', icon: '◔', tone: 'not-started' },
  in_progress: { label: '进行中', icon: '◑', tone: 'in-progress' },
  overdue: { label: '已过期', icon: '⚠', tone: 'overdue' },
  completed: { label: '已完成', icon: '✓', tone: 'completed' },
}

const notifyProviderMeta = {
  bark: { label: 'Bark', icon: '📱' },
  email: { label: '邮箱', icon: '✉️' },
  feishu: { label: '飞书', icon: '💬' },
  dingtalk: { label: '钉钉', icon: '🔔' },
  qq: { label: 'QQ', icon: '🐧' },
  gotify: { label: 'Gotify', icon: '📨' },
}

const listColorPalette = [
  { accent: '#2a7fff', bg: '#eaf3ff', border: '#bfd9ff', soft: '#5a7fbb', strong: '#215fc0' },
  { accent: '#1aa772', bg: '#e7f8f1', border: '#b9ead7', soft: '#4f8a74', strong: '#18845b' },
  { accent: '#e05a33', bg: '#fff0ea', border: '#f4c7b9', soft: '#a46855', strong: '#b94727' },
  { accent: '#8d5cf6', bg: '#f2edff', border: '#d7c8ff', soft: '#7760b7', strong: '#6e45cf' },
  { accent: '#cc8a12', bg: '#fff5df', border: '#f0d39a', soft: '#9d7a33', strong: '#a96f0e' },
  { accent: '#0f9fb3', bg: '#e4f8fb', border: '#b7e7ed', soft: '#4a8790', strong: '#127f91' },
  { accent: '#d14d8b', bg: '#ffeaf4', border: '#f2bfd6', soft: '#a56784', strong: '#b13e75' },
  { accent: '#5f6b7a', bg: '#eef2f6', border: '#d0d8e1', soft: '#6f7d8e', strong: '#4f5a67' },
]

function normalizeQuadrant(priority) {
  return toDisplayPriority(priority)
}

function toDisplayPriority(priority) {
  if (priority === 'q1' || priority === 'q2' || priority === 'high') {
    return 'high'
  }
  if (priority === 'q3' || priority === 'medium') {
    return 'medium'
  }
  return 'low'
}

function getPriorityMeta(priority) {
  return priorityOptions.find((item) => item.value === toDisplayPriority(priority)) || priorityOptions[1]
}

function getPrioritySelectClass(priority) {
  return `priority-${toDisplayPriority(priority)}`
}

function getRecurrenceLabel(rule) {
  return recurrenceOptions.find((item) => item.value === rule)?.label || '不重复'
}

const weekdayRecurrenceHint = computed(() => {
  return `当前“工作日”按每周从${getWeekStartDayLabel(weekStartDay.value)}开始计算，工作日为 ${getWorkdayLabelText(weekStartDay.value)}，休息日为 ${getWeekendLabelText(weekStartDay.value)}。`
})

function getTaskStatusMeta(status) {
  return taskStatusMeta[status] || taskStatusMeta.pending
}

function normalizeTagName(value) {
  return String(value || '').trim().replace(/^#+/, '').toLowerCase()
}

function uniqueTags(tags) {
  const seen = new Set()
  const result = []
  for (const item of Array.isArray(tags) ? tags : []) {
    const cleaned = normalizeTagName(item)
    if (!cleaned || seen.has(cleaned)) {
      continue
    }
    seen.add(cleaned)
    result.push(cleaned)
  }
  return result
}

function uniqueChannels(channels) {
  const seen = new Set()
  const result = []
  for (const item of Array.isArray(channels) ? channels : []) {
    const cleaned = String(item || '').trim().toLowerCase()
    if (!cleaned || seen.has(cleaned)) {
      continue
    }
    seen.add(cleaned)
    result.push(cleaned)
  }
  return result
}

function addTag(target, rawValue) {
  const nextTag = normalizeTagName(rawValue)
  if (!nextTag) {
    return
  }
  target.splice(0, target.length, ...uniqueTags([...target, nextTag]))
}

function removeTag(target, tag) {
  const normalized = normalizeTagName(tag)
  target.splice(0, target.length, ...target.filter((item) => item !== normalized))
}

function getTagSuggestions(inputValue, selectedTags) {
  const keyword = normalizeTagName(inputValue)
  if (!keyword) {
    return []
  }
  const selected = new Set(uniqueTags(selectedTags))
  return props.tags
    .filter((item) => item.name.includes(keyword) && !selected.has(item.name))
    .slice(0, 6)
}

function getTagMeta(tagName) {
  return props.tags.find((item) => item.name === normalizeTagName(tagName)) || null
}

function getTagStyle(tagName) {
  const color = getTagMeta(tagName)?.color
  if (!color) {
    return {}
  }
  return {
    '--tag-accent': color,
    '--tag-bg': `${color}18`,
    '--tag-border': `${color}55`,
  }
}

function commitQuickTag() {
  addTag(props.taskForm.tags, quickTagInput.value)
  quickTagInput.value = ''
}

function commitDetailTag() {
  addTag(detailForm.tags, detailTagInput.value)
  detailTagInput.value = ''
}

function formatDate(dateText) {
  if (!dateText) {
    return '-'
  }
  return String(dateText).split('T')[0]
}

function parseFilterDate(value, boundary = 'start') {
  if (!value) {
    return null
  }
  const suffix = boundary === 'end' ? 'T23:59:59' : 'T00:00:00'
  const parsed = new Date(`${value}${suffix}`)
  return Number.isNaN(parsed.getTime()) ? null : parsed
}

function formatDateLabel(value) {
  const parts = parseDateParts(value)
  if (!parts) {
    return value
  }
  const date = new Date(parts.year, parts.month - 1, parts.day)
  return date.toLocaleDateString('zh-CN', {
    month: 'numeric',
    day: 'numeric',
    weekday: 'short',
  })
}

function formatRelativeGroupLabel(value) {
  if (!value) {
    return ''
  }
  const target = parseDateParts(value)
  if (!target) {
    return value
  }
  const targetDate = new Date(target.year, target.month - 1, target.day)
  const today = new Date()
  today.setHours(0, 0, 0, 0)
  const diff = Math.round((targetDate.getTime() - today.getTime()) / 86400000)
  if (diff === 0) {
    return `今天 · ${formatDateLabel(value)}`
  }
  if (diff === 1) {
    return `明天 · ${formatDateLabel(value)}`
  }
  if (diff === -1) {
    return `昨天 · ${formatDateLabel(value)}`
  }
  return formatDateLabel(value)
}

function isInboxList(list) {
  return String(list?.name || '').trim().toLowerCase() === 'inbox'
}

function getDisplayListName(list) {
  if (isInboxList(list)) {
    return '收集箱'
  }
  return list?.name || ''
}

function getListColorMeta(list) {
  if (!list) {
    return listColorPalette[0]
  }
  const raw = String(list.id ?? list.name ?? '0')
  let hash = 0
  for (const char of raw) {
    hash = ((hash * 31) + char.charCodeAt(0)) >>> 0
  }
  return listColorPalette[hash % listColorPalette.length]
}

function getListColorStyle(list) {
  const color = getListColorMeta(list)
  return {
    '--list-accent': color.accent,
    '--list-bg': color.bg,
    '--list-border': color.border,
    '--list-soft': color.soft,
    '--list-strong': color.strong,
  }
}

function getTaskListColorStyle(task) {
  const list = props.lists.find((item) => String(item.id) === String(task?.list_id))
  return getListColorStyle(list)
}

function getTaskMarkerStyle(task) {
  const style = getTaskListColorStyle(task)
  return {
    ...style,
    '--marker-accent': style['--list-accent'] || '#3650cf',
    '--marker-border': style['--list-border'] || '#d9e2f2',
  }
}

function getTaskSourceLabel(task) {
  const provider = task?.source?.provider
  if (!provider || provider === 'timeassistant') {
    return ''
  }
  return task?.source?.label || provider
}

function formatMonthLabel(value) {
  const parts = parseDateParts(value)
  const date = parts
    ? new Date(parts.year, parts.month - 1, parts.day || 1)
    : new Date(value)
  return date.toLocaleDateString('zh-CN', {
    year: 'numeric',
    month: 'long',
  })
}

function formatDateTimeShort(dateText) {
  if (!dateText) {
    return ''
  }
  const parts = parseDateParts(dateText)
  if (!parts) {
    return formatDate(dateText)
  }
  return `${parts.month}/${parts.day} ${String(parts.hour).padStart(2, '0')}:${String(parts.minute).padStart(2, '0')}`
}

function getTaskTimeRangeLabel(task) {
  if (!task) {
    return ''
  }
  return formatWallClockRange(task.start_at, task.due_date)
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

function formatCapacityDateLabel(value) {
  if (!value) {
    return ''
  }
  return formatDate(`${value}T00:00:00`)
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

function toDateTimeLocal(dateText) {
  if (!dateText || dateText === '-') {
    return ''
  }
  return String(dateText).replace('Z', '').slice(0, 16)
}

function getNowDateTimeLocal() {
  const now = new Date()
  now.setSeconds(0, 0)
  return [
    now.getFullYear(),
    String(now.getMonth() + 1).padStart(2, '0'),
    String(now.getDate()).padStart(2, '0'),
  ].join('-') + `T${String(now.getHours()).padStart(2, '0')}:${String(now.getMinutes()).padStart(2, '0')}`
}

function toCalendarDateTime(dateKey, hours = 9, minutes = 0) {
  return `${dateKey}T${String(hours).padStart(2, '0')}:${String(minutes).padStart(2, '0')}`
}

function getCalendarPixelsPerMinute() {
  return 56 / 60
}

function getCalendarSnapMinutes() {
  return 5
}

function toDateKey(date) {
  return [
    date.getFullYear(),
    String(date.getMonth() + 1).padStart(2, '0'),
    String(date.getDate()).padStart(2, '0'),
  ].join('-')
}

function addDays(base, offset) {
  const date = new Date(base)
  date.setDate(date.getDate() + offset)
  return date
}

function startOfWeek(base) {
  return getStartOfWeek(base, weekStartDay.value)
}

function startOfMonthGrid(base) {
  const date = new Date(base.getFullYear(), base.getMonth(), 1)
  return startOfWeek(date)
}

function getTaskCalendarSource(task) {
  return task.start_at || task.due_date || task.reminder_at || null
}

function resetAdvancedForm() {
  advancedForm.title = ''
  advancedForm.description = ''
  advancedForm.priority = 'medium'
  advancedForm.estimated_duration_minutes = ''
  advancedForm.weekly_goal_id = ''
  advancedForm.start_at = ''
  advancedForm.due_date = ''
  advancedForm.reminder_at = ''
  advancedForm.auto_complete_on_overdue = false
  advancedForm.tags_text = ''
  advancedForm.notify_enabled = false
  advancedForm.notify_offset_minutes = 30
  advancedForm.notify_channels = []
  advancedForm.recurrence_rule = ''
  advancedForm.recurrence_interval = 1
  advancedForm.recurrence_days_text = ''
  advancedForm.recurrence_end_at = ''
}

function openAdvancedModal() {
  advancedForm.title = props.taskForm.title || ''
  advancedForm.description = props.taskForm.description || ''
  advancedForm.priority = props.taskForm.priority || 'medium'
  advancedForm.estimated_duration_minutes = props.taskForm.estimated_duration_minutes || ''
  advancedForm.weekly_goal_id = props.taskForm.weekly_goal_id || ''
  advancedForm.start_at = props.taskForm.start_at || ''
  advancedForm.due_date = props.taskForm.due_date || ''
  advancedForm.reminder_at = props.taskForm.reminder_at || ''
  advancedForm.auto_complete_on_overdue = Boolean(props.taskForm.auto_complete_on_overdue)
  advancedForm.notify_enabled = Boolean(props.taskForm.notify_enabled)
  advancedForm.notify_offset_minutes = props.taskForm.notify_offset_minutes || 30
  advancedForm.notify_channels = Array.isArray(props.taskForm.notify_channels) ? [...props.taskForm.notify_channels] : []
  advancedForm.recurrence_rule = props.taskForm.recurrence_rule || ''
  advancedForm.recurrence_interval = props.taskForm.recurrence_interval || 1
  advancedForm.recurrence_days_text = Array.isArray(props.taskForm.recurrence_days)
    ? props.taskForm.recurrence_days.join(', ')
    : ''
  advancedForm.recurrence_end_at = props.taskForm.recurrence_end_at || ''
  advancedModalOpen.value = true
}

function closeAdvancedModal() {
  advancedModalOpen.value = false
}

function setQuickPriority(value) {
  props.taskForm.priority = value
}

function setAdvancedPriority(value) {
  advancedForm.priority = value
}

function setDetailPriority(value) {
  detailForm.priority = value
}

function toggleQuickPanel(panel) {
  openQuickPanel.value = openQuickPanel.value === panel ? '' : panel
}

function applyReminderPreset(target, minutes) {
  target.notify_enabled = true
  target.notify_offset_minutes = minutes
  if (!target.reminder_at) {
    target.reminder_at = target.due_date || target.start_at || ''
  }
}

function clearReminder(target) {
  target.notify_enabled = false
  target.notify_offset_minutes = 30
  target.reminder_at = ''
  if (Array.isArray(target.notify_channels)) {
    target.notify_channels = []
  }
}

function ensureNotifyChannels(target) {
  if (!target.notify_enabled || !Array.isArray(target.notify_channels)) {
    return
  }
  target.notify_channels = sanitizeNotifyChannels(target.notify_channels)
  if (!target.notify_channels.length) {
    if (enabledNotifyProviderValues.value.includes('bark')) {
      target.notify_channels = ['bark']
      return
    }
    target.notify_channels = enabledNotifyProviders.value[0]
      ? [enabledNotifyProviders.value[0].value]
      : []
  }
}

function toggleNotifyChannel(target, provider) {
  if (!Array.isArray(target.notify_channels)) {
    target.notify_channels = []
  }
  if (!enabledNotifyProviderValues.value.includes(provider)) {
    return
  }
  const current = new Set(uniqueChannels(target.notify_channels))
  if (current.has(provider)) {
    current.delete(provider)
  } else {
    current.add(provider)
  }
  target.notify_channels = Array.from(current)
}

function hasNotifyChannel(target, provider) {
  return sanitizeNotifyChannels(target.notify_channels).includes(provider)
}

function submitAdvancedTask() {
  const payload = {
    title: advancedForm.title,
    description: advancedForm.description || null,
    priority: advancedForm.priority,
    estimated_duration_minutes: advancedForm.estimated_duration_minutes || null,
    weekly_goal_id: advancedForm.weekly_goal_id ? Number(advancedForm.weekly_goal_id) : null,
    start_at: advancedForm.start_at || null,
    due_date: advancedForm.due_date || null,
    reminder_at: advancedForm.reminder_at || null,
    auto_complete_on_overdue: advancedForm.auto_complete_on_overdue,
    notify_enabled: advancedForm.notify_enabled,
    notify_offset_minutes: Number(advancedForm.notify_offset_minutes || 30),
    notify_channels: uniqueChannels(advancedForm.notify_channels),
    recurrence_rule: advancedForm.recurrence_rule || null,
    recurrence_interval: Number(advancedForm.recurrence_interval || 1),
  }

  const tags = advancedForm.tags_text
    .split(',')
    .map((item) => item.trim())
    .filter(Boolean)
  if (tags.length) {
    payload.tags = tags
  }

  const recurrenceDays = advancedForm.recurrence_days_text
    .split(',')
    .map((item) => item.trim())
    .filter(Boolean)
    .map((item) => Number(item))
    .filter((item) => Number.isInteger(item))
  if (recurrenceDays.length) {
    payload.recurrence_days = recurrenceDays
  }

  if (advancedForm.recurrence_end_at) {
    payload.recurrence_end_at = advancedForm.recurrence_end_at
  }

  emit('create-advanced-task', payload)
  closeAdvancedModal()
  resetAdvancedForm()
}

function syncDetailForm(task) {
  detailAutoSave.isSyncing = true
  detailForm.title = task?.title || ''
  detailForm.description = task?.description || ''
  detailForm.priority = toDisplayPriority(task?.priority || 'medium')
  detailForm.estimated_duration_minutes = task?.estimated_duration_minutes || ''
  detailForm.weekly_goal_id = task?.weekly_goal_id ? String(task.weekly_goal_id) : ''
  detailForm.tags = Array.isArray(task?.tags) ? [...task.tags] : []
  detailForm.start_at = toDateTimeLocal(task?.start_at)
  detailForm.due_date = toDateTimeLocal(task?.due_date)
  detailForm.auto_complete_on_overdue = Boolean(task?.auto_complete_on_overdue)
  detailForm.notify_enabled = Boolean(task?.notify_enabled)
  detailForm.notify_offset_minutes = Number(task?.notify_offset_minutes ?? 15)
  detailForm.notify_channels = sanitizeNotifyChannels(Array.isArray(task?.notify_channels) ? [...task.notify_channels] : [])
  detailForm.recurrence_rule = task?.recurrence_rule || ''
  detailForm.recurrence_interval = Number(task?.recurrence_interval || 1)
  detailForm.recurrence_end_at = toDateTimeLocal(task?.recurrence_end_at)
  detailForm.recurrence_days_text = Array.isArray(task?.recurrence_days) ? task.recurrence_days.join(', ') : ''
  detailTagInput.value = ''
  detailAutoSave.lastSnapshot = task ? buildDetailSnapshot() : ''
  window.setTimeout(() => {
    detailAutoSave.isSyncing = false
  }, 0)
}

function formatReminderSummary(task) {
  if (!task?.notify_enabled && !task?.reminder_at) {
    return '不提醒'
  }

  if (typeof task?.notify_offset_minutes === 'number') {
    const minutes = task.notify_offset_minutes
    if (minutes === 0) {
      return '任务时间到时提醒'
    }
    if (minutes % 60 === 0) {
      return `任务时间前 ${minutes / 60} 小时提醒`
    }
    return `任务时间前 ${minutes} 分钟提醒`
  }

  return task?.reminder_at ? formatDateTimeShort(task.reminder_at) : '不提醒'
}

const selectedList = computed(() => {
  return props.lists.find((item) => String(item.id) === String(props.selectedListId)) || null
})

const groupedLists = computed(() => {
  return props.listGroups.map((group) => ({
    ...group,
    lists: props.lists.filter((item) => String(item.group_id) === String(group.id)),
  }))
})

const ungroupedLists = computed(() => {
  return props.lists.filter((item) => item.group_id === null || item.group_id === undefined)
})

const inboxList = computed(() => {
  return props.lists.find((item) => isInboxList(item)) || null
})

const rootLists = computed(() => {
  return ungroupedLists.value.filter((item) => !isInboxList(item))
})

const moveTaskOptions = computed(() => {
  const taskId = moveTaskId.value || selectedTask.value?.id
  const task = props.allTasks.find((item) => String(item.id) === String(taskId)) || null
  if (!task) {
    return []
  }
  return props.lists.filter((item) => String(item.id) !== String(task.list_id))
})

const enabledNotifyProviders = computed(() => {
  return props.notifyConfigs
    .filter((item) => item?.enabled)
    .map((item) => ({
      value: item.provider,
      label: notifyProviderMeta[item.provider]?.label || item.provider,
      icon: notifyProviderMeta[item.provider]?.icon || '🔔',
    }))
})

const enabledNotifyProviderValues = computed(() => {
  return enabledNotifyProviders.value.map((item) => item.value)
})

function sanitizeNotifyChannels(channels) {
  const allowed = new Set(enabledNotifyProviderValues.value)
  return uniqueChannels(channels).filter((item) => allowed.has(item))
}

const allTags = computed(() => {
  const counts = new Map()
  for (const task of props.allTasks) {
    for (const tag of Array.isArray(task.tags) ? task.tags : []) {
      const key = normalizeTagName(tag)
      if (!key) {
        continue
      }
      counts.set(key, (counts.get(key) || 0) + 1)
    }
  }
  return props.tags.map((tag) => ({
    ...tag,
    count: counts.get(tag.name) || 0,
  }))
})

const visibleSidebarTags = computed(() => {
  return sidebarTagsExpanded.value ? allTags.value : allTags.value.slice(0, 5)
})

function shouldUseTaskSearch() {
  return currentView.value === 'list'
    && (
      props.showCompleted
      || (!props.selectedListId && !props.selectedGroupId && !props.selectedTag)
    )
}

const filteredTasks = computed(() => {
  if (!shouldUseTaskSearch()) {
    return props.tasks
  }
  const keyword = searchFilters.keyword.trim().toLowerCase()
  const dateFrom = parseFilterDate(searchFilters.dateFrom, 'start')
  const dateTo = parseFilterDate(searchFilters.dateTo, 'end')

  return props.tasks.filter((task) => {
    if (keyword && !getTaskSearchText(task).includes(keyword)) {
      return false
    }
    if (searchFilters.listId && String(task.list_id) !== String(searchFilters.listId)) {
      return false
    }
    if (searchFilters.tag && !uniqueTags(task.tags).includes(searchFilters.tag)) {
      return false
    }
    if (searchFilters.priority && toDisplayPriority(task.priority) !== searchFilters.priority) {
      return false
    }
    if (searchFilters.status && String(task.status) !== searchFilters.status) {
      return false
    }
    if (dateFrom || dateTo) {
      const candidates = [task.start_at, task.due_date]
        .map((value) => (value ? new Date(value) : null))
        .filter((value) => value && !Number.isNaN(value.getTime()))
      if (!candidates.length) {
        return false
      }
      const inRange = candidates.some((value) => {
        if (dateFrom && value < dateFrom) {
          return false
        }
        if (dateTo && value > dateTo) {
          return false
        }
        return true
      })
      if (!inRange) {
        return false
      }
    }
    return true
  })
})

const pendingTasks = computed(() => filteredTasks.value.filter((item) => item.status !== 'completed'))
const completedTasks = computed(() => filteredTasks.value.filter((item) => item.status === 'completed'))
const globalPendingTaskCount = computed(() => Number(props.taskStats?.pending_count || props.allTasks.filter((item) => item.status !== 'completed').length))
const globalActiveTaskCount = computed(() => Number(props.taskStats?.active_count || props.allTasks.filter((item) => item.status !== 'completed').length))
const globalScheduledTaskCount = computed(() => {
  return Number(props.taskStats?.scheduled_pending_count || props.allTasks.filter((item) => item.status !== 'completed' && Boolean(getTaskCalendarSource(item))).length)
})
const completedTaskCount = computed(() => Number(props.taskStats?.completed_count || props.allTasks.filter((item) => item.status === 'completed').length))
const selectedTask = computed(() => {
  return filteredTasks.value.find((item) => String(item.id) === String(props.selectedTaskId))
    || props.tasks.find((item) => String(item.id) === String(props.selectedTaskId))
    || null
})
const activeTasks = computed(() => filteredTasks.value.filter((item) => item.status !== 'completed'))
const hasActiveSearchFilters = computed(() => {
  return Object.values(searchFilters).some((value) => String(value || '').trim() !== '')
})
const searchResultSummary = computed(() => {
  if (!hasActiveSearchFilters.value) {
    return ''
  }
  return `已筛选 ${filteredTasks.value.length} / ${props.tasks.length} 条任务`
})
const activeMetadataFilterCount = computed(() => {
  return [
    searchFilters.listId,
    searchFilters.tag,
    searchFilters.dateFrom,
    searchFilters.dateTo,
    searchFilters.priority,
    searchFilters.status,
  ].filter((value) => String(value || '').trim() !== '').length
})
const quadrantGroups = computed(() => {
  const groups = {
    high: [],
    medium: [],
    low: [],
  }

  for (const task of activeTasks.value) {
    groups[normalizeQuadrant(task.priority)].push(task)
  }

  return groups
})

const boardTitle = computed(() => {
  if (props.showCompleted) {
    return '已完成'
  }
  if (props.selectedTag) {
    return `#${props.selectedTag}`
  }
  if (currentView.value === 'quadrant') {
    return '优先级看板'
  }
  if (currentView.value === 'calendar') {
    return '日历'
  }
  if (props.selectedGroupId) {
    return props.listGroups.find((item) => String(item.id) === String(props.selectedGroupId))?.name || '分组'
  }
  return selectedList.value ? getDisplayListName(selectedList.value) : '所有'
})

const isInboxBoard = computed(() => {
  return currentView.value === 'list'
    && selectedList.value
    && isInboxList(selectedList.value)
    && !props.selectedTag
    && !props.showCompleted
})

const selectedScopeHint = computed(() => {
  if (props.selectedListId && selectedList.value) {
    if (isInboxList(selectedList.value)) {
      return `当前清单：${getDisplayListName(selectedList.value)}`
    }
    if (selectedList.value.group_id) {
      const group = props.listGroups.find((item) => String(item.id) === String(selectedList.value.group_id))
      if (group) {
        return `当前清单：${group.name}/${getDisplayListName(selectedList.value)}`
      }
    }
    return `当前清单：${getDisplayListName(selectedList.value)}`
  }
  if (props.selectedGroupId) {
    const group = props.listGroups.find((item) => String(item.id) === String(props.selectedGroupId))
    return group ? `当前分组：${group.name}` : ''
  }
  return ''
})

const boardFocusStats = computed(() => {
  const activeCount = pendingTasks.value.length
  const scheduledCount = pendingTasks.value.filter((task) => Boolean(getTaskCalendarSource(task))).length
  const highCount = pendingTasks.value.filter((task) => normalizeQuadrant(task.priority) === 'high').length
  const completedCount = completedTasks.value.length
  return [
    { label: props.showCompleted ? '已完成' : '待处理', value: props.showCompleted ? completedCount : activeCount, hint: props.showCompleted ? '当前范围完成量' : '当前范围未完成任务' },
    { label: '已排程', value: scheduledCount, hint: '已有开始或截止时间' },
    { label: '高优先', value: highCount, hint: '需要优先聚焦' },
  ]
})

function getTaskRowMetaItems(task) {
  const items = []
  const timeRange = getTaskTimeRangeLabel(task)
  if (timeRange) {
    items.push({ key: 'time', label: timeRange, className: 'time-meta-badge' })
  }
  for (const tag of (task.tags || []).slice(0, 3)) {
    items.push({ key: `tag-${tag}`, label: `#${tag}`, className: 'tag-meta-badge', style: getTagStyle(tag) })
  }
  if (!props.showCompleted) {
    items.push({ key: 'priority', label: getPriorityMeta(task.priority).label, className: `priority-meta-badge priority-${normalizeQuadrant(task.priority)}` })
  }
  const duration = formatEstimatedDuration(task.estimated_duration_minutes)
  if (duration) {
    items.push({ key: 'duration', label: duration, className: 'duration-meta-badge' })
  }
  if (!props.showCompleted && task.recurrence_rule) {
    items.push({ key: 'repeat', label: getRecurrenceLabel(task.recurrence_rule), className: 'repeat-meta-badge' })
  }
  if (showTaskListNameInRows.value && getTaskListName(task)) {
    items.push({ key: 'list', label: getTaskListName(task), className: 'list-meta-badge' })
  }
  if (getTaskSourceLabel(task)) {
    items.push({ key: 'source', label: `来源 ${getTaskSourceLabel(task)}`, className: 'source-meta-badge' })
  }
  return items
}

const showTaskListNameInRows = computed(() => {
  return currentView.value === 'list'
    && !props.selectedListId
})

const showBoardSearch = computed(() => {
  return shouldUseTaskSearch()
})

const shouldGroupTasksByDate = computed(() => showBoardSearch.value)

const canCreateTaskInCurrentContext = computed(() => {
  return currentView.value === 'list'
    && !props.showCompleted
    && !props.selectedTag
    && Boolean(props.selectedListId)
})

const showEmptyGroupState = computed(() => {
  return currentView.value === 'list'
    && !props.showCompleted
    && !props.selectedTag
    && Boolean(props.selectedGroupId)
    && !props.selectedListId
    && !filteredTasks.value.length
})

function getTaskGroupDate(task, completed = false) {
  if (completed) {
    return formatDate(task?.completed_at)
  }
  return formatDate(task?.due_date || task?.start_at)
}

function getTaskGroupLabel(task, completed = false) {
  const dateKey = getTaskGroupDate(task, completed)
  if (!dateKey || dateKey === '-') {
    return completed ? '未记录完成时间' : '未安排时间'
  }
  return formatRelativeGroupLabel(dateKey)
}

function buildTaskDateGroups(tasks, completed = false) {
  const groups = new Map()
  for (const task of tasks) {
    const dateKey = getTaskGroupDate(task, completed)
    const key = dateKey && dateKey !== '-' ? dateKey : (completed ? 'undated-completed' : 'undated-open')
    if (!groups.has(key)) {
      groups.set(key, {
        key,
        label: getTaskGroupLabel(task, completed),
        tasks: [],
      })
    }
    groups.get(key).tasks.push(task)
  }
  return Array.from(groups.values()).sort((a, b) => {
    const aUndated = String(a.key).startsWith('undated')
    const bUndated = String(b.key).startsWith('undated')
    if (aUndated || bUndated) {
      if (aUndated && bUndated) {
        return 0
      }
      return aUndated ? 1 : -1
    }
    if (completed) {
      return String(b.key).localeCompare(String(a.key))
    }
    return String(a.key).localeCompare(String(b.key))
  })
}

const pendingTaskGroups = computed(() => buildTaskDateGroups(pendingTasks.value, false))
const completedTaskGroups = computed(() => buildTaskDateGroups(completedTasks.value, true))

const calendarUsesBackend = computed(() => ['month', 'week'].includes(calendarMode.value))

const groupScopedListIds = computed(() => {
  if (!props.selectedGroupId) {
    return null
  }
  return new Set(
    props.lists
      .filter((item) => String(item.group_id) === String(props.selectedGroupId))
      .map((item) => String(item.id)),
  )
})

const scheduledTasks = computed(() => {
  return activeTasks.value
    .filter((task) => Boolean(getTaskCalendarSource(task)))
    .map((task) => ({
      ...task,
      calendarDate: formatDate(getTaskCalendarSource(task)),
    }))
    .sort((a, b) => String(getTaskCalendarSource(a)).localeCompare(String(getTaskCalendarSource(b))))
})

const backendCalendarDays = computed(() => {
  if (!calendarData.value?.days) {
    return []
  }
  const listIdSet = groupScopedListIds.value
  return calendarData.value.days.map((day) => {
    const parts = parseDateParts(day.date)
    const date = parts ? new Date(parts.year, parts.month - 1, parts.day) : new Date(`${day.date}T00:00:00`)
    return {
      key: day.date,
      date,
      tasks: (day.tasks || []).filter((task) => {
        if (task.status === 'completed') {
          return false
        }
        if (!listIdSet) {
          return true
        }
        return listIdSet.has(String(task.list_id))
      }),
      isCurrentMonth: date.getMonth() === calendarAnchor.value.getMonth(),
      isToday: day.date === toDateKey(new Date()),
    }
  })
})

const unscheduledTasks = computed(() => {
  if (calendarUsesBackend.value && calendarData.value?.unscheduled_tasks) {
    const listIdSet = groupScopedListIds.value
    return calendarData.value.unscheduled_tasks.filter((task) => {
      if (task.status === 'completed') {
        return false
      }
      if (!listIdSet) {
        return true
      }
      return listIdSet.has(String(task.list_id))
    })
  }
  return activeTasks.value.filter((task) => !getTaskCalendarSource(task))
})

const calendarHeaderLabel = computed(() => {
  if (calendarMode.value === 'month') {
    return formatMonthLabel(calendarAnchor.value)
  }
  if (calendarMode.value === 'week') {
    const start = startOfWeek(calendarAnchor.value)
    const end = addDays(start, 6)
    return `${formatDateLabel(toDateKey(start))} - ${formatDateLabel(toDateKey(end))}`
  }
  if (calendarMode.value === 'three-day') {
    const end = addDays(calendarAnchor.value, 2)
    return `${formatDateLabel(toDateKey(calendarAnchor.value))} - ${formatDateLabel(toDateKey(end))}`
  }
  if (calendarMode.value === 'day') {
    return formatDateLabel(toDateKey(calendarAnchor.value))
  }
  return '按时间顺序查看'
})

const visibleCalendarDays = computed(() => {
  if (calendarUsesBackend.value) {
    return backendCalendarDays.value
  }
  if (calendarMode.value === 'log') {
    return []
  }

  let start
  let count
  if (calendarMode.value === 'month') {
    start = startOfMonthGrid(calendarAnchor.value)
    count = 42
  } else if (calendarMode.value === 'week') {
    start = startOfWeek(calendarAnchor.value)
    count = 7
  } else if (calendarMode.value === 'three-day') {
    start = new Date(calendarAnchor.value)
    count = 3
  } else {
    start = new Date(calendarAnchor.value)
    count = 1
  }

  return Array.from({ length: count }, (_, index) => {
    const date = addDays(start, index)
    const key = toDateKey(date)
    return {
      key,
      date,
      tasks: scheduledTasks.value.filter((task) => task.calendarDate === key),
      isCurrentMonth: date.getMonth() === calendarAnchor.value.getMonth(),
      isToday: key === toDateKey(new Date()),
    }
  })
})

const isTimeAxisCalendar = computed(() => ['week', 'three-day', 'day'].includes(calendarMode.value))

const calendarTimeSlots = computed(() => {
  return Array.from({ length: 24 }, (_, hour) => ({
    key: `slot-${hour}`,
    hour,
    label: `${String(hour).padStart(2, '0')}:00`,
  }))
})

const timeAxisDays = computed(() => {
  return visibleCalendarDays.value.map((day) => {
    const layouts = buildTimeAxisTaskLayouts(day.tasks || [], day.key)
      .filter((layout) => !(timeAxisDrag.active && String(layout.task.id) === String(timeAxisDrag.taskId)))
      .map((layout) => ({
        ...layout,
        isDragging: false,
      }))

    if (timeAxisDrag.active && day.key === timeAxisDrag.dayKey) {
      const task = props.allTasks.find((item) => String(item.id) === String(timeAxisDrag.taskId))
      if (task) {
        layouts.push({
          task,
          top: timeAxisDrag.currentTop,
          height: timeAxisDrag.currentHeight,
          left: timeAxisDrag.left,
          width: timeAxisDrag.width,
          isDragging: true,
        })
      }
    }

    return {
      ...day,
      layouts,
    }
  })
})

const logGroups = computed(() => {
  const groups = new Map()
  for (const task of [...scheduledTasks.value].sort((a, b) => String(getTaskCalendarSource(b)).localeCompare(String(getTaskCalendarSource(a))))) {
    const key = task.calendarDate
    if (!groups.has(key)) {
      groups.set(key, [])
    }
    groups.get(key).push(task)
  }
  return Array.from(groups.entries()).map(([date, items]) => ({ date, items }))
})

async function requestCalendarView() {
  if (!props.token || currentView.value !== 'calendar' || !calendarUsesBackend.value) {
    return
  }
  calendarLoading.value = true
  try {
    const params = new URLSearchParams({
      view: calendarMode.value,
      date: toDateKey(calendarAnchor.value),
      include_unscheduled: 'true',
    })
    if (props.selectedListId) {
      params.set('list_id', props.selectedListId)
    }
    if (props.selectedTag) {
      params.set('tag', props.selectedTag)
    }
    const response = await fetch(`${apiBase}/api/tasks/calendar?${params.toString()}`, {
      headers: {
        Authorization: `Bearer ${props.token}`,
      },
    })
    const data = await response.json().catch(() => ({}))
    if (!response.ok) {
      throw new Error(data.message || 'Calendar request failed')
    }
    calendarData.value = data
    weekStartDay.value = normalizeWeekStartDay(data?.week_start_day || weekStartDay.value)
  } catch (error) {
    calendarData.value = null
  } finally {
    calendarLoading.value = false
  }
}

async function requestUserPreferences() {
  if (!props.token) {
    return
  }
  try {
    const response = await fetch(`${apiBase}/api/user-preferences`, {
      headers: {
        Authorization: `Bearer ${props.token}`,
      },
    })
    const data = await response.json().catch(() => ({}))
    if (!response.ok) {
      throw new Error(data.message || 'User preferences request failed')
    }
    weekStartDay.value = normalizeWeekStartDay(data?.preference?.week_start_day)
  } catch (error) {
    weekStartDay.value = 'monday'
  }
}

async function requestDailyCapacity() {
  if (!props.token) {
    return
  }
  try {
    const params = new URLSearchParams()
    if (dailyCapacity.value?.date) {
      params.set('date', dailyCapacity.value.date)
    }
    const response = await fetch(`${apiBase}/api/tasks/daily-capacity${params.toString() ? `?${params.toString()}` : ''}`, {
      headers: {
        Authorization: `Bearer ${props.token}`,
      },
    })
    const data = await response.json().catch(() => ({}))
    if (!response.ok) {
      throw new Error(data.message || 'Daily capacity request failed')
    }
    dailyCapacity.value = data
  } catch (error) {
    dailyCapacity.value = null
  }
}

async function shiftDailyCapacityDate(offsetDays) {
  if (!props.token) {
    return
  }
  const currentDate = dailyCapacity.value?.date
  if (!currentDate) {
    await requestDailyCapacity()
    return
  }
  const targetDate = shiftDateKey(currentDate, offsetDays)
  if (!targetDate) {
    return
  }
  try {
    const response = await fetch(`${apiBase}/api/tasks/daily-capacity?date=${targetDate}`, {
      headers: {
        Authorization: `Bearer ${props.token}`,
      },
    })
    const data = await response.json().catch(() => ({}))
    if (!response.ok) {
      throw new Error(data.message || 'Daily capacity request failed')
    }
    dailyCapacity.value = data
  } catch (error) {
    // Keep the current view if the date switch request fails.
  }
}

function openCalendarTaskModal(dayKey) {
  if (!props.selectedListId || isTaskOpenSuppressed()) {
    return
  }
  calendarTaskForm.title = ''
  calendarTaskForm.start_at = toCalendarDateTime(dayKey, 9, 0)
  calendarTaskForm.due_date = toCalendarDateTime(dayKey, 10, 0)
  calendarTaskModalOpen.value = true
}

function closeCalendarTaskModal() {
  calendarTaskModalOpen.value = false
  calendarTaskForm.title = ''
  calendarTaskForm.start_at = ''
  calendarTaskForm.due_date = ''
}

function submitCalendarTask() {
  const title = String(calendarTaskForm.title || '').trim()
  if (!title || !props.selectedListId) {
    return
  }
  emit('create-advanced-task', {
    title,
    description: null,
    priority: 'medium',
    start_at: calendarTaskForm.start_at || null,
    due_date: calendarTaskForm.due_date || null,
  })
  closeCalendarTaskModal()
}

function onCalendarTaskDragStart(task, event) {
  suppressTaskOpenUntil.value = Date.now() + 300
  draggedCalendarTask.value = task
  event.dataTransfer.effectAllowed = 'move'
  event.dataTransfer.setData('text/plain', String(task.id))
}

function onCalendarTaskDragEnd() {
  suppressTaskOpenUntil.value = Date.now() + 300
  draggedCalendarTask.value = null
}

function onCalendarDayDragOver(event) {
  event.preventDefault()
}

function getTimeAxisDayKeyFromPointer(event) {
  const hovered = document.elementFromPoint(event.clientX, event.clientY)
  const dayElement = hovered?.closest?.('[data-time-axis-day-key]')
  return dayElement?.dataset?.timeAxisDayKey || ''
}

function toCalendarDateTimeByMinutes(dayKey, totalMinutes) {
  const safeMinutes = Math.max(0, Math.min((24 * 60) - getCalendarSnapMinutes(), totalMinutes))
  const hours = Math.floor(safeMinutes / 60)
  const minutes = safeMinutes % 60
  return toCalendarDateTime(dayKey, hours, minutes)
}

function buildTimeAxisTaskLayouts(tasks, dayKey) {
  const candidates = tasks
    .map((task) => {
      const range = getTaskRangeForDay(task, dayKey)
      if (!range) {
        return null
      }
      return { task, ...range }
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
  return candidates.map((item) => {
    const top = (item.startMinutes / 60) * 56
    const height = Math.max(28, ((item.endMinutes - item.startMinutes) / 60) * 56)
    const width = `calc(${100 / laneCount}% - 6px)`
    const left = `calc(${(100 / laneCount) * item.laneIndex}% + 3px)`
    return {
      task: item.task,
      top,
      height,
      left,
      width,
    }
  })
}

function onCalendarDayDrop(dayKey, event) {
  event.preventDefault()
  const task = draggedCalendarTask.value
  suppressTaskOpenUntil.value = Date.now() + 300
  draggedCalendarTask.value = null
  if (!task) {
    return
  }
  const sourceText = task.start_at || task.due_date
  if (!sourceText) {
    return
  }
  const sourceDate = buildWallClockDate(parseDateParts(sourceText))
  const targetDate = buildWallClockDate(parseDateParts(`${dayKey}T00:00:00`))
  if (!sourceDate || !targetDate || Number.isNaN(sourceDate.getTime()) || Number.isNaN(targetDate.getTime())) {
    return
  }
  const sourceDay = new Date(Date.UTC(
    sourceDate.getUTCFullYear(),
    sourceDate.getUTCMonth(),
    sourceDate.getUTCDate(),
  ))
  const offsetDays = Math.round((targetDate.getTime() - sourceDay.getTime()) / 86400000)
  if (!offsetDays) {
    return
  }
  emit('update-task', task.id, {
    start_at: addDaysToDateTime(task.start_at, offsetDays),
    due_date: addDaysToDateTime(task.due_date, offsetDays),
    reminder_at: addDaysToDateTime(task.reminder_at, offsetDays),
  })
}

function stopTimeAxisTaskDrag() {
  timeAxisDrag.active = false
  timeAxisDrag.hasMoved = false
  timeAxisDrag.mode = 'move'
  timeAxisDrag.taskId = null
  timeAxisDrag.dayKey = ''
  timeAxisDrag.sourceDayKey = ''
  timeAxisDrag.pointerId = null
  timeAxisDrag.pendingTaskId = null
  timeAxisDrag.pendingDayKey = ''
  timeAxisDrag.pendingMode = 'move'
  timeAxisDrag.startY = 0
  timeAxisDrag.startX = 0
  timeAxisDrag.originalTop = 0
  timeAxisDrag.currentTop = 0
  timeAxisDrag.height = 0
  timeAxisDrag.currentHeight = 0
  timeAxisDrag.width = '100%'
  timeAxisDrag.left = '0px'
  timeAxisDrag.minuteOffset = 0
  timeAxisDrag.edgeMinuteOffset = 0
  window.removeEventListener('pointermove', onTimeAxisTaskDragMove)
  window.removeEventListener('pointerup', onTimeAxisTaskDragEnd)
  window.removeEventListener('pointercancel', onTimeAxisTaskDragEnd)
}

function onTimeAxisTaskDragMove(event) {
  if (!timeAxisDrag.pendingTaskId && !timeAxisDrag.active) {
    return
  }
  if (!timeAxisDrag.active) {
    const deltaY = Math.abs(event.clientY - timeAxisDrag.startY)
    const deltaX = Math.abs(event.clientX - timeAxisDrag.startX)
    if (Math.max(deltaY, deltaX) < 4) {
      return
    }
    timeAxisDrag.active = true
    timeAxisDrag.hasMoved = true
    timeAxisDrag.mode = timeAxisDrag.pendingMode
    timeAxisDrag.taskId = timeAxisDrag.pendingTaskId
    timeAxisDrag.sourceDayKey = timeAxisDrag.pendingDayKey
    timeAxisDrag.dayKey = timeAxisDrag.pendingDayKey
    suppressTaskOpenUntil.value = Date.now() + 300
  }
  const pixelsPerMinute = getCalendarPixelsPerMinute()
  const snapMinutes = getCalendarSnapMinutes()
  const snapPx = pixelsPerMinute * snapMinutes
  const minHeight = snapPx
  const dayHeight = 24 * 56

  if (timeAxisDrag.mode === 'resize-start') {
    const maxTop = (timeAxisDrag.originalTop + timeAxisDrag.height) - minHeight
    const rawTop = timeAxisDrag.originalTop + (event.clientY - timeAxisDrag.startY)
    const snappedTop = Math.round(rawTop / snapPx) * snapPx
    const clampedTop = Math.max(0, Math.min(maxTop, snappedTop))
    timeAxisDrag.currentTop = clampedTop
    timeAxisDrag.currentHeight = (timeAxisDrag.originalTop + timeAxisDrag.height) - clampedTop
    timeAxisDrag.minuteOffset = Math.round((clampedTop - timeAxisDrag.originalTop) / pixelsPerMinute)
    timeAxisDrag.edgeMinuteOffset = 0
    return
  }

  if (timeAxisDrag.mode === 'resize-end') {
    const maxHeight = dayHeight - timeAxisDrag.originalTop
    const rawHeight = timeAxisDrag.height + (event.clientY - timeAxisDrag.startY)
    const snappedHeight = Math.round(rawHeight / snapPx) * snapPx
    const clampedHeight = Math.max(minHeight, Math.min(maxHeight, snappedHeight))
    timeAxisDrag.currentTop = timeAxisDrag.originalTop
    timeAxisDrag.currentHeight = clampedHeight
    timeAxisDrag.minuteOffset = 0
    timeAxisDrag.edgeMinuteOffset = Math.round((clampedHeight - timeAxisDrag.height) / pixelsPerMinute)
    return
  }

  const hoveredDayKey = getTimeAxisDayKeyFromPointer(event)
  if (hoveredDayKey) {
    timeAxisDrag.dayKey = hoveredDayKey
  }
  const maxTop = dayHeight - timeAxisDrag.height
  const rawTop = timeAxisDrag.originalTop + (event.clientY - timeAxisDrag.startY)
  const snappedTop = Math.round(rawTop / snapPx) * snapPx
  const clampedTop = Math.max(0, Math.min(maxTop, snappedTop))
  timeAxisDrag.currentTop = clampedTop
  timeAxisDrag.currentHeight = timeAxisDrag.height
  timeAxisDrag.minuteOffset = Math.round((clampedTop - timeAxisDrag.originalTop) / pixelsPerMinute)
  timeAxisDrag.edgeMinuteOffset = 0
}

function onTimeAxisTaskDragEnd() {
  if (!timeAxisDrag.pendingTaskId && !timeAxisDrag.active) {
    return
  }
  if (!timeAxisDrag.active) {
    const taskId = timeAxisDrag.pendingTaskId
    stopTimeAxisTaskDrag()
    if (taskId) {
      emit('select-task', taskId)
    }
    return
  }
  const taskId = timeAxisDrag.taskId
  const dragMode = timeAxisDrag.mode
  const minuteOffset = timeAxisDrag.minuteOffset
  const edgeMinuteOffset = timeAxisDrag.edgeMinuteOffset
  const finalTop = timeAxisDrag.currentTop
  const finalHeight = timeAxisDrag.currentHeight
  const dragDayKey = timeAxisDrag.dayKey
  const sourceDayKey = timeAxisDrag.sourceDayKey
  suppressTaskOpenUntil.value = Date.now() + 300
  stopTimeAxisTaskDrag()
  if (!taskId) {
    return
  }
  const task = props.allTasks.find((item) => String(item.id) === String(taskId))
  if (!task) {
    return
  }
  if (dragMode === 'resize-start' || dragMode === 'resize-end') {
    const pixelsPerMinute = getCalendarPixelsPerMinute()
    const startMinutes = Math.round(finalTop / pixelsPerMinute)
    const endMinutes = Math.max(startMinutes + getCalendarSnapMinutes(), Math.round((finalTop + finalHeight) / pixelsPerMinute))
    const nextStartAt = toCalendarDateTimeByMinutes(dragDayKey, startMinutes)
    const nextDueDate = toCalendarDateTimeByMinutes(dragDayKey, endMinutes)
    const payload = {
      start_at: nextStartAt,
      due_date: nextDueDate,
    }
    if (dragMode === 'resize-start' && task.reminder_at) {
      payload.reminder_at = addMinutesToDateTime(task.reminder_at, minuteOffset)
    }
    emit('update-task', task.id, payload)
    return
  }
  if (!minuteOffset && !edgeMinuteOffset) {
    const dayOffset = getDayOffset(sourceDayKey, dragDayKey)
    if (!dayOffset) {
      return
    }
  }
  const dayOffset = getDayOffset(sourceDayKey, dragDayKey)
  emit('update-task', task.id, {
    start_at: addMinutesToDateTime(addDaysToDateTime(task.start_at, dayOffset), minuteOffset),
    due_date: addMinutesToDateTime(addDaysToDateTime(task.due_date, dayOffset), minuteOffset),
    reminder_at: addMinutesToDateTime(addDaysToDateTime(task.reminder_at, dayOffset), minuteOffset),
  })
}

function startTimeAxisTaskDrag(layout, dayKey, event, mode = 'move') {
  if (event.button !== 0) {
    return
  }
  timeAxisDrag.active = false
  timeAxisDrag.hasMoved = false
  timeAxisDrag.mode = 'move'
  timeAxisDrag.taskId = null
  timeAxisDrag.dayKey = ''
  timeAxisDrag.pointerId = event.pointerId
  timeAxisDrag.pendingTaskId = layout.task.id
  timeAxisDrag.pendingDayKey = dayKey
  timeAxisDrag.pendingMode = mode
  timeAxisDrag.startY = event.clientY
  timeAxisDrag.startX = event.clientX
  timeAxisDrag.originalTop = layout.top
  timeAxisDrag.currentTop = layout.top
  timeAxisDrag.height = layout.height
  timeAxisDrag.currentHeight = layout.height
  timeAxisDrag.width = layout.width
  timeAxisDrag.left = layout.left
  timeAxisDrag.minuteOffset = 0
  timeAxisDrag.edgeMinuteOffset = 0
  window.addEventListener('pointermove', onTimeAxisTaskDragMove)
  window.addEventListener('pointerup', onTimeAxisTaskDragEnd)
  window.addEventListener('pointercancel', onTimeAxisTaskDragEnd)
}

function isTaskOpenSuppressed() {
  return Date.now() < suppressTaskOpenUntil.value
}

function openTaskFromCalendar(taskId) {
  if (!taskId || isTaskOpenSuppressed()) {
    return
  }
  emit('select-task', taskId)
}

function formatCalendarDragTime(top) {
  const totalMinutes = Math.max(0, Math.round(top / getCalendarPixelsPerMinute()))
  const hours = Math.floor(totalMinutes / 60)
  const minutes = totalMinutes % 60
  return `${String(hours).padStart(2, '0')}:${String(minutes).padStart(2, '0')}`
}

function getTimeAxisTaskDensity(layout) {
  if ((layout.height || 0) < 44) {
    return 'compact'
  }
  if ((layout.height || 0) < 72) {
    return 'medium'
  }
  return 'full'
}

function getTimeAxisTaskTimeLabel(task, density) {
  const startText = task.start_at ? formatDateTimeShort(task.start_at) : ''
  const dueText = task.due_date ? formatDateTimeShort(task.due_date) : ''
  if (density === 'compact') {
    return ''
  }
  if (density === 'medium') {
    return startText || dueText
  }
  if (startText && dueText) {
    return `${startText} - ${dueText}`
  }
  return startText || dueText
}

function getTimeAxisTaskExtraMeta(task, density) {
  if (density !== 'full' || !task) {
    return []
  }
  const meta = []
  if (task.priority) {
    meta.push({
      type: 'priority',
      label: getPriorityMeta(task.priority).label,
    })
  }
  const list = props.lists.find((item) => String(item.id) === String(task.list_id))
  if (list) {
    meta.push({
      type: 'list',
      label: getDisplayListName(list),
    })
  }
  if (task.notify_enabled || task.reminder_at) {
    meta.push({
      type: 'reminder',
      label: formatReminderSummary(task),
    })
  }
  if (task.recurrence_rule) {
    meta.push({
      type: 'repeat',
      label: getRecurrenceLabel(task.recurrence_rule),
    })
  }
  const taskTags = uniqueTags(task.tags).slice(0, 2)
  for (const tag of taskTags) {
    meta.push({
      type: 'tag',
      label: `#${tag}`,
    })
  }
  return meta.slice(0, 6)
}

function getTimeAxisTaskDescription(task, density) {
  if (density !== 'full') {
    return ''
  }
  return String(task?.description || '').trim()
}

function getTimeAxisTaskMetaClass(item, task) {
  if (!item?.type) {
    return ''
  }
  if (item.type === 'priority') {
    return `meta-priority-${toDisplayPriority(task?.priority)}`
  }
  return ''
}

function getTaskListName(task) {
  const list = props.lists.find((item) => String(item.id) === String(task?.list_id))
  return list ? getDisplayListName(list) : ''
}

function getTaskSearchText(task) {
  return [
    task?.title,
    task?.description,
    getTaskListName(task),
    getTaskSourceLabel(task),
    ...(Array.isArray(task?.tags) ? task.tags : []),
  ]
    .filter(Boolean)
    .join(' ')
    .toLowerCase()
}

function closeMobileSidebar() {
  mobileSidebarOpen.value = false
  mobileSidebarExpanded.value = false
}

function toggleMobileSidebar() {
  mobileSidebarOpen.value = !mobileSidebarOpen.value
  if (!mobileSidebarOpen.value) {
    mobileSidebarExpanded.value = false
  }
}

function handleSelectList(listId) {
  closeMobileSidebar()
  emit('select-list', listId)
}

function handleSelectListGroup(groupId) {
  closeMobileSidebar()
  emit('select-list-group', groupId)
}

function handleSelectTag(tagName) {
  closeMobileSidebar()
  currentView.value = 'list'
  emit('select-tag', tagName)
}

function handleSelectCompleted() {
  closeMobileSidebar()
  currentView.value = 'list'
  emit('select-completed')
}

function handleSelectGlobalList() {
  closeMobileSidebar()
  currentView.value = 'list'
  emit('select-list', '')
}

function handleSelectGlobalQuadrant() {
  closeMobileSidebar()
  currentView.value = 'quadrant'
  emit('select-tag', '')
}

function handleSelectGlobalCalendar() {
  closeMobileSidebar()
  currentView.value = 'calendar'
  emit('select-tag', '')
}

function handleOpenSettings() {
  closeMobileSidebar()
  emit('open-settings')
}

function isMobileSheetLayout() {
  return typeof window !== 'undefined' && window.innerWidth <= 760
}

function toggleMobileSidebarExpanded() {
  if (!isMobileSheetLayout()) {
    return
  }
  if (Date.now() < mobileSidebarDrag.suppressClickUntil) {
    return
  }
  mobileSidebarExpanded.value = !mobileSidebarExpanded.value
}

function startMobileSidebarResize(event) {
  if (!isMobileSheetLayout() || !mobileSidebarOpen.value) {
    return
  }
  event.currentTarget?.setPointerCapture?.(event.pointerId)
  mobileSidebarDrag.active = true
  mobileSidebarDrag.pointerId = event.pointerId
  mobileSidebarDrag.startY = event.clientY
  mobileSidebarDrag.moved = false
  mobileSidebarDragY.value = 0
}

function moveMobileSidebarResize(event) {
  if (!mobileSidebarDrag.active || mobileSidebarDrag.pointerId !== event.pointerId) {
    return
  }
  mobileSidebarDragY.value = Math.max(-160, Math.min(180, event.clientY - mobileSidebarDrag.startY))
  if (Math.abs(mobileSidebarDragY.value) > 8) {
    mobileSidebarDrag.moved = true
  }
}

function endMobileSidebarResize(event) {
  if (!mobileSidebarDrag.active || mobileSidebarDrag.pointerId !== event.pointerId) {
    return
  }
  event.currentTarget?.releasePointerCapture?.(event.pointerId)
  const delta = mobileSidebarDragY.value
  const closeThreshold = mobileSidebarExpanded.value ? 132 : 88
  if (delta <= -42) {
    mobileSidebarExpanded.value = true
  } else if (delta >= closeThreshold) {
    closeMobileSidebar()
  } else if (delta >= 42) {
    mobileSidebarExpanded.value = false
  }
  if (mobileSidebarDrag.moved) {
    mobileSidebarDrag.suppressClickUntil = Date.now() + 260
  }
  mobileSidebarDrag.active = false
  mobileSidebarDrag.pointerId = null
  mobileSidebarDrag.startY = 0
  mobileSidebarDrag.moved = false
  mobileSidebarDragY.value = 0
}

function startMobileRowSwipe(taskId, event) {
  if (!isMobileSheetLayout() || currentView.value !== 'list') {
    return
  }
  event.currentTarget?.setPointerCapture?.(event.pointerId)
  mobileRowSwipe.activeTaskId = String(taskId)
  mobileRowSwipe.pointerId = event.pointerId
  mobileRowSwipe.startX = event.clientX
  mobileRowSwipe.offsetX = 0
  mobileRowSwipe.dragging = false
}

function moveMobileRowSwipe(taskId, event) {
  if (mobileRowSwipe.pointerId !== event.pointerId || String(mobileRowSwipe.activeTaskId) !== String(taskId)) {
    return
  }
  const nextOffset = Math.max(-132, Math.min(96, event.clientX - mobileRowSwipe.startX))
  if (Math.abs(nextOffset) > 8) {
    mobileRowSwipe.dragging = true
  }
  mobileRowSwipe.offsetX = nextOffset
}

function resetMobileRowSwipe() {
  mobileRowSwipe.activeTaskId = null
  mobileRowSwipe.pointerId = null
  mobileRowSwipe.startX = 0
  mobileRowSwipe.offsetX = 0
  mobileRowSwipe.dragging = false
}

function endMobileRowSwipe(task, event) {
  if (mobileRowSwipe.pointerId !== event.pointerId || String(mobileRowSwipe.activeTaskId) !== String(task.id)) {
    return
  }
  event.currentTarget?.releasePointerCapture?.(event.pointerId)
  const offset = mobileRowSwipe.offsetX
  const wasDragging = mobileRowSwipe.dragging
  if (offset >= 72 && !showCompleted.value) {
    resetMobileRowSwipe()
    mobileRowSwipe.suppressClickUntil = Date.now() + 320
    handleToggleTask(task)
    return
  }
  if (offset <= -72) {
    mobileRowSwipe.offsetX = -108
    mobileRowSwipe.pointerId = null
    mobileRowSwipe.startX = 0
    mobileRowSwipe.dragging = false
    mobileRowSwipe.suppressClickUntil = Date.now() + 320
    return
  }
  resetMobileRowSwipe()
  if (wasDragging) {
    mobileRowSwipe.suppressClickUntil = Date.now() + 220
  }
}

function getMobileRowOffset(taskId) {
  return String(mobileRowSwipe.activeTaskId) === String(taskId) ? mobileRowSwipe.offsetX : 0
}

function isMobileRowActionsOpen(taskId) {
  return String(mobileRowSwipe.activeTaskId) === String(taskId) && mobileRowSwipe.offsetX <= -72
}

function handleTaskRowClick(taskId) {
  if (Date.now() < mobileRowSwipe.suppressClickUntil) {
    return
  }
  emit('select-task', taskId)
}

function isDetailSectionExpanded(section) {
  return !isMobileSheetLayout() || mobileDetailSections[section]
}

function toggleDetailSection(section) {
  if (!isMobileSheetLayout()) {
    return
  }
  mobileDetailSections[section] = !mobileDetailSections[section]
}

function startMobileDetailDismiss(event) {
  if (!selectedTask.value || !isMobileSheetLayout()) {
    return
  }
  event.currentTarget?.setPointerCapture?.(event.pointerId)
  mobileDetailDrag.active = true
  mobileDetailDrag.pointerId = event.pointerId
  mobileDetailDrag.startY = event.clientY
  mobileDetailDragY.value = 0
}

function moveMobileDetailDismiss(event) {
  if (!mobileDetailDrag.active || mobileDetailDrag.pointerId !== event.pointerId) {
    return
  }
  const offset = Math.max(0, event.clientY - mobileDetailDrag.startY)
  mobileDetailDragY.value = offset
}

function endMobileDetailDismiss(event) {
  if (!mobileDetailDrag.active || mobileDetailDrag.pointerId !== event.pointerId) {
    return
  }
  event.currentTarget?.releasePointerCapture?.(event.pointerId)
  const shouldClose = mobileDetailDragY.value >= 88
  mobileDetailDrag.active = false
  mobileDetailDrag.pointerId = null
  mobileDetailDrag.startY = 0
  mobileDetailDragY.value = 0
  if (shouldClose) {
    emit('close-task-detail')
  }
}

watch(selectedTask, (task) => {
  mobileDetailSections.summary = true
  mobileDetailSections.basics = true
  mobileDetailSections.schedule = true
  mobileDetailSections.tags = false
  if (detailAutoSave.timer) {
    window.clearTimeout(detailAutoSave.timer)
    detailAutoSave.timer = null
  }
  syncDetailForm(task)
}, { immediate: true })

watch(enabledNotifyProviderValues, () => {
  syncNotifyTargetsWithEnabledProviders()
})

watch(
  () => [currentView.value, calendarMode.value],
  () => {
    if (timeAxisDrag.active) {
      stopTimeAxisTaskDrag()
    }
    emit('view-change', currentView.value)
    emit('calendar-mode-change', calendarMode.value)
  },
  { immediate: true },
)

watch(
  () => props.initialView,
  (value) => {
    if (['list', 'quadrant', 'calendar'].includes(value) && currentView.value !== value) {
      currentView.value = value
    }
  },
)

watch(
  () => props.initialCalendarMode,
  (value) => {
    if (['log', 'month', 'week', 'three-day', 'day'].includes(value) && calendarMode.value !== value) {
      calendarMode.value = value
    }
  },
)

watch(loadMoreSentinel, () => {
  bindLoadMoreObserver()
})

watch(
  () => [
    currentView.value,
    calendarMode.value,
    toDateKey(calendarAnchor.value),
    props.selectedListId,
    props.selectedGroupId,
    props.selectedTag,
    props.allTasks.map((item) => `${item.id}:${item.updated_at || ''}:${item.start_at || ''}:${item.due_date || ''}`).join('|'),
  ],
  () => {
    requestCalendarView().catch(() => {})
  },
  { immediate: true },
)

watch(
  () => [
    detailForm.title,
    detailForm.description,
    detailForm.priority,
    detailForm.estimated_duration_minutes,
    detailForm.weekly_goal_id,
    detailForm.start_at,
    detailForm.due_date,
    detailForm.auto_complete_on_overdue,
    detailForm.notify_enabled,
    detailForm.notify_offset_minutes,
    JSON.stringify(detailForm.notify_channels),
    detailForm.recurrence_rule,
    detailForm.recurrence_interval,
    detailForm.recurrence_end_at,
    detailForm.recurrence_days_text,
    JSON.stringify(detailForm.tags),
  ],
  () => {
    if (!selectedTask.value || detailAutoSave.isSyncing) {
      return
    }
    if (detailAutoSave.timer) {
      window.clearTimeout(detailAutoSave.timer)
    }
    detailAutoSave.timer = window.setTimeout(() => {
      submitDetailUpdate({ silent: true })
    }, 450)
  },
)

watch(
  () => props.allTasks,
  () => {
    requestDailyCapacity()
  },
)

watch(
  () => props.token,
  () => {
    requestDailyCapacity()
  },
)

function startResize(target, event) {
  activeResize.value = {
    target,
    startX: event.clientX,
    sidebarWidth: sidebarWidth.value,
    detailWidth: detailWidth.value,
  }
  window.addEventListener('pointermove', onResizeMove)
  window.addEventListener('pointerup', stopResize)
}

function onResizeMove(event) {
  if (!activeResize.value) {
    return
  }

  const delta = event.clientX - activeResize.value.startX
  if (activeResize.value.target === 'sidebar') {
    sidebarWidth.value = Math.min(280, Math.max(160, activeResize.value.sidebarWidth + delta))
  }
  if (activeResize.value.target === 'detail') {
    detailWidth.value = Math.min(380, Math.max(220, activeResize.value.detailWidth - delta))
  }
}

function emitLoadMoreTasks() {
  if (!props.hasMoreTasks || props.loadingMoreTasks) {
    return
  }
  emit('load-more-tasks')
}

function bindLoadMoreObserver() {
  if (typeof window === 'undefined' || !('IntersectionObserver' in window)) {
    return
  }
  if (loadMoreObserver) {
    loadMoreObserver.disconnect()
  }
  loadMoreObserver = new window.IntersectionObserver((entries) => {
    if (entries.some((entry) => entry.isIntersecting)) {
      emitLoadMoreTasks()
    }
  }, {
    root: null,
    rootMargin: '240px 0px',
    threshold: 0,
  })
  if (loadMoreSentinel.value) {
    loadMoreObserver.observe(loadMoreSentinel.value)
  }
}

function stopResize() {
  activeResize.value = null
  window.removeEventListener('pointermove', onResizeMove)
  window.removeEventListener('pointerup', stopResize)
}

function toggleListMenu(listId) {
  const nextValue = openListMenuId.value === listId ? null : listId
  openListMenuId.value = nextValue
  openGroupMenuId.value = null
  openTaskMenuId.value = null
}

function toggleGroupMenu(groupId) {
  const nextValue = openGroupMenuId.value === groupId ? null : groupId
  openGroupMenuId.value = nextValue
  openListMenuId.value = null
  openTaskMenuId.value = null
}

function toggleGroupCollapse(groupId) {
  const value = String(groupId)
  if (collapsedGroupIds.value.includes(value)) {
    collapsedGroupIds.value = collapsedGroupIds.value.filter((item) => item !== value)
    return
  }
  collapsedGroupIds.value = [...collapsedGroupIds.value, value]
}

function isGroupCollapsed(groupId) {
  return collapsedGroupIds.value.includes(String(groupId))
}

function toggleTaskMenu(taskId) {
  const nextValue = openTaskMenuId.value === taskId ? null : taskId
  openTaskMenuId.value = nextValue
  openListMenuId.value = null
  openGroupMenuId.value = null
}

function toggleNotifyDropdown(name) {
  openNotifyDropdown.value = openNotifyDropdown.value === name ? '' : name
}

function getNotifySummary(target) {
  const channels = sanitizeNotifyChannels(target?.notify_channels)
  if (!channels.length) {
    return '选择通知组件'
  }
  return channels.map((item) => notifyProviderMeta[item]?.label || item).join('、')
}

function syncNotifyTargetsWithEnabledProviders() {
  props.taskForm.notify_channels = sanitizeNotifyChannels(props.taskForm.notify_channels)
  detailForm.notify_channels = sanitizeNotifyChannels(detailForm.notify_channels)
  advancedForm.notify_channels = sanitizeNotifyChannels(advancedForm.notify_channels)
}

function closeMenusOnOutsideClick(event) {
  const target = event.target
  if (!(target instanceof Element)) {
    return
  }

  if (!target.closest('.list-menu-wrap, .task-menu, .row-menu-trigger, .menu-trigger')) {
    openGroupMenuId.value = null
    openListMenuId.value = null
    openTaskMenuId.value = null
  }
  if (!target.closest('.group-create-popover, .section-add-button')) {
    groupCreatePopoverOpen.value = false
  }
  if (!target.closest('.notify-multi-select')) {
    openNotifyDropdown.value = ''
  }
  if (!target.closest('.capacity-task-marker')) {
    openCapacityMarkerKey.value = ''
  }
}

function renameList(list) {
  openListMenuId.value = null
  renameModalTitle.value = '修改清单名称'
  renameModalValue.value = list.name
  renameTarget.value = { type: 'list', id: list.id, original: list.name }
  renameModalOpen.value = true
}

function openCreateListModal(groupId = null) {
  listCreateGroupId.value = groupId
  listCreateName.value = ''
  listCreateModalOpen.value = true
}

function closeCreateListModal() {
  listCreateModalOpen.value = false
  listCreateName.value = ''
  listCreateGroupId.value = null
}

function openMoveListModal(list) {
  if (!props.listGroups.length) {
    noticeModalTitle.value = '无法移动清单'
    noticeModalMessage.value = '请先创建清单分组。'
    noticeModalOpen.value = true
    return
  }
  listMoveSourceId.value = list.id
  listMoveTargetId.value = list.group_id ? String(list.group_id) : String(props.listGroups[0].id)
  listMoveModalOpen.value = true
}

function closeMoveListModal() {
  listMoveModalOpen.value = false
  listMoveTargetId.value = ''
  listMoveSourceId.value = null
}

function submitMoveListToGroup() {
  if (!listMoveSourceId.value || !listMoveTargetId.value) {
    return
  }
  emit('update-list', listMoveSourceId.value, { group_id: Number(listMoveTargetId.value) })
  closeMoveListModal()
}

function submitCreateList() {
  const nextName = String(listCreateName.value || '').trim()
  if (!nextName) {
    return
  }
  emit('create-list', {
    name: nextName,
    groupId: listCreateGroupId.value,
  })
  closeCreateListModal()
}

function closeRenameModal() {
  renameModalOpen.value = false
  renameModalTitle.value = ''
  renameModalValue.value = ''
  renameTarget.value = { type: '', id: null, original: '' }
}

function submitRename() {
  const nextValue = String(renameModalValue.value || '').trim()
  if (!nextValue || nextValue === renameTarget.value.original) {
    closeRenameModal()
    return
  }
  if (renameTarget.value.type === 'list') {
    emit('update-list', renameTarget.value.id, { name: nextValue })
  } else if (renameTarget.value.type === 'group') {
    emit('update-list-group', renameTarget.value.id, { name: nextValue })
  }
  closeRenameModal()
}

function openConfirmDialog(title, message, action) {
  confirmModalTitle.value = title
  confirmModalMessage.value = message
  confirmAction.value = action
  confirmModalOpen.value = true
}

function closeConfirmDialog() {
  confirmModalOpen.value = false
  confirmModalTitle.value = ''
  confirmModalMessage.value = ''
  confirmAction.value = null
}

function submitConfirmDialog() {
  if (typeof confirmAction.value === 'function') {
    confirmAction.value()
  }
  closeConfirmDialog()
}

function closeNoticeModal() {
  noticeModalOpen.value = false
  noticeModalTitle.value = ''
  noticeModalMessage.value = ''
}

function createGroup() {
  groupCreateName.value = `分组 ${props.listGroups.length + 1}`
  groupCreatePopoverOpen.value = true
}

function closeCreateGroupPopover() {
  groupCreatePopoverOpen.value = false
  groupCreateName.value = ''
}

function submitCreateGroup() {
  const nextName = String(groupCreateName.value || '').trim()
  if (!nextName) {
    return
  }
  emit('create-list-group', nextName)
  closeCreateGroupPopover()
}

function renameGroup(group) {
  openGroupMenuId.value = null
  renameModalTitle.value = '修改分组名称'
  renameModalValue.value = group.name
  renameTarget.value = { type: 'group', id: group.id, original: group.name }
  renameModalOpen.value = true
}

function addListToGroup(group) {
  openGroupMenuId.value = null
  openCreateListModal(group.id)
}

function togglePinGroup(group) {
  openGroupMenuId.value = null
  emit('update-list-group', group.id, { is_pinned: !group.is_pinned })
}

function removeGroup(group) {
  openGroupMenuId.value = null
  openConfirmDialog(
    '解散分组',
    `确定解散分组「${group.name}」吗？组内清单会保留为未分组。`,
    () => emit('delete-list-group', group.id),
  )
}

function assignListToGroup(list) {
  openListMenuId.value = null
  openMoveListModal(list)
}

function removeListFromGroup(list) {
  openListMenuId.value = null
  emit('update-list', list.id, { group_id: null })
}

function removeList(list) {
  openListMenuId.value = null
  openConfirmDialog(
    '删除清单',
    `确定删除清单「${getDisplayListName(list)}」吗？`,
    () => emit('delete-list', list.id),
  )
}

function openTask(taskId) {
  openTaskMenuId.value = null
  emit('select-task', taskId)
}

function removeTask(task) {
  openTaskMenuId.value = null
  openConfirmDialog(
    '删除任务',
    `确定删除任务「${task.title}」吗？`,
    () => emit('delete-task', task.id),
  )
}

function promptPostponeTask(task) {
  openTaskMenuId.value = null
  if (!task) {
    return
  }
  postponeTaskId.value = task.id
  postponeDueDate.value = toDateTimeLocal(task.due_date || task.start_at || '')
  postponeModalOpen.value = true
}

function requiresReopenDueDate(task) {
  if (!task || task.status !== 'completed' || !task.auto_complete_on_overdue || !task.due_date) {
    return false
  }
  const dueAt = new Date(task.due_date)
  return !Number.isNaN(dueAt.getTime()) && dueAt.getTime() < Date.now()
}

function promptReopenTask(task) {
  openTaskMenuId.value = null
  if (!task) {
    return
  }
  reopenTaskId.value = task.id
  reopenDueDate.value = getNowDateTimeLocal()
  reopenModalOpen.value = true
}

function promptMoveTask(task) {
  openTaskMenuId.value = null
  if (!task) {
    return
  }
  const options = props.lists.filter((item) => String(item.id) !== String(task.list_id))
  if (!options.length) {
    return
  }
  moveTaskId.value = task.id
  moveTargetListId.value = String(options[0].id)
  moveModalOpen.value = true
}

function toggleOverdueCleanup(task) {
  openTaskMenuId.value = null
  if (!task || task.status === 'completed') {
    return
  }
  emit('update-task', task.id, {
    auto_complete_on_overdue: !task.auto_complete_on_overdue,
  })
}

function closePostponeModal() {
  postponeModalOpen.value = false
  postponeTaskId.value = null
  postponeDueDate.value = ''
}

function closeReopenModal() {
  reopenModalOpen.value = false
  reopenTaskId.value = null
  reopenDueDate.value = ''
}

function closeMoveModal() {
  moveModalOpen.value = false
  moveTaskId.value = null
  moveTargetListId.value = ''
}

function submitPostponeTask() {
  if (!postponeTaskId.value || !postponeDueDate.value) {
    return
  }
  emit('postpone-task', postponeTaskId.value, postponeDueDate.value)
  closePostponeModal()
}

function submitMoveTask() {
  if (!moveTaskId.value || !moveTargetListId.value) {
    return
  }
  emit('move-task', moveTaskId.value, moveTargetListId.value)
  closeMoveModal()
}

function isCompletingTask(taskId) {
  return completingTaskIds.value.includes(String(taskId))
}

function handleToggleTask(task) {
  openTaskMenuId.value = null
  if (!task) {
    emit('toggle-task', task)
    return
  }
  if (task.status === 'completed') {
    if (requiresReopenDueDate(task)) {
      promptReopenTask(task)
      return
    }
    emit('toggle-task', task)
    return
  }

  const taskId = String(task.id)
  if (isCompletingTask(taskId)) {
    return
  }

  completingTaskIds.value = [...completingTaskIds.value, taskId]
  window.setTimeout(() => {
    emit('toggle-task', task)
    completingTaskIds.value = completingTaskIds.value.filter((item) => item !== taskId)
  }, 420)
}

function submitReopenTask() {
  if (!reopenTaskId.value || !reopenDueDate.value) {
    return
  }
  const selectedDueAt = new Date(reopenDueDate.value)
  if (Number.isNaN(selectedDueAt.getTime()) || selectedDueAt.getTime() < Date.now()) {
    noticeModalTitle.value = '时间无效'
    noticeModalMessage.value = '新的截止时间不能早于当前时间。'
    noticeModalOpen.value = true
    return
  }
  const task = props.allTasks.find((item) => String(item.id) === String(reopenTaskId.value))
  if (!task) {
    closeReopenModal()
    return
  }
  emit('toggle-task', task, { dueDate: reopenDueDate.value })
  closeReopenModal()
}

function buildDetailPayload() {
  const tags = uniqueTags(detailForm.tags)

  const recurrenceDays = detailForm.recurrence_days_text
    .split(',')
    .map((item) => item.trim())
    .filter(Boolean)
    .map((item) => Number(item))
    .filter((item) => Number.isInteger(item) && item >= 0 && item <= 6)

  const payload = {
    title: detailForm.title,
    description: detailForm.description || null,
    priority: detailForm.priority,
    estimated_duration_minutes: detailForm.estimated_duration_minutes || null,
    weekly_goal_id: detailForm.weekly_goal_id ? Number(detailForm.weekly_goal_id) : null,
    start_at: detailForm.start_at || null,
    due_date: detailForm.due_date || null,
    reminder_at: null,
    auto_complete_on_overdue: detailForm.auto_complete_on_overdue,
    notify_enabled: detailForm.notify_enabled,
    notify_offset_minutes: Math.max(0, Math.min(30, Number(detailForm.notify_offset_minutes || 0))),
    notify_channels: uniqueChannels(detailForm.notify_channels),
    tags,
  }

  if (detailForm.recurrence_rule) {
    payload.recurrence_rule = detailForm.recurrence_rule
    payload.recurrence_interval = Math.max(1, Number(detailForm.recurrence_interval || 1))
    if (detailForm.recurrence_end_at) {
      payload.recurrence_end_at = detailForm.recurrence_end_at
    }
    if (detailForm.recurrence_rule === 'weekly' && recurrenceDays.length) {
      payload.recurrence_days = recurrenceDays
    }
  } else {
    payload.recurrence_rule = null
  }

  return payload
}

function buildDetailSnapshot() {
  return JSON.stringify(buildDetailPayload())
}

function submitDetailUpdate(options = {}) {
  if (!selectedTask.value) {
    return
  }

  const snapshot = buildDetailSnapshot()
  if (snapshot === detailAutoSave.lastSnapshot) {
    return
  }

  detailAutoSave.lastSnapshot = snapshot
  emit('update-task', selectedTask.value.id, buildDetailPayload())
  if (detailAutoSave.feedbackTimer) {
    window.clearTimeout(detailAutoSave.feedbackTimer)
  }
  detailAutoSave.feedbackVisible = true
  detailAutoSave.feedbackTimer = window.setTimeout(() => {
    detailAutoSave.feedbackVisible = false
    detailAutoSave.feedbackTimer = null
  }, options.silent ? 900 : 1200)
}

function onQuadrantDragStart(task, event) {
  event.dataTransfer.effectAllowed = 'move'
  event.dataTransfer.setData('text/plain', String(task.id))
}

function onQuadrantDragOver(quadrantKey, event) {
  event.preventDefault()
  dragOverQuadrant.value = quadrantKey
}

function onQuadrantDrop(quadrantKey, event) {
  event.preventDefault()
  dragOverQuadrant.value = ''
  const taskId = Number(event.dataTransfer.getData('text/plain'))
  const task = props.tasks.find((item) => item.id === taskId)
  if (!task || normalizeQuadrant(task.priority) === quadrantKey) {
    return
  }
  emit('update-task', taskId, { priority: quadrantKey })
}

function navigateCalendar(step) {
  if (calendarMode.value === 'month') {
    calendarAnchor.value = new Date(calendarAnchor.value.getFullYear(), calendarAnchor.value.getMonth() + step, 1)
    return
  }
  const offset = calendarMode.value === 'week' ? 7 : calendarMode.value === 'three-day' ? 3 : 1
  calendarAnchor.value = addDays(calendarAnchor.value, step * offset)
}

function resetCalendarToToday() {
  calendarAnchor.value = new Date()
}

function resetSearchFilters() {
  searchFilters.keyword = ''
  searchFilters.listId = ''
  searchFilters.tag = ''
  searchFilters.dateFrom = ''
  searchFilters.dateTo = ''
  searchFilters.priority = ''
  searchFilters.status = ''
}

onMounted(() => {
  document.addEventListener('pointerdown', closeMenusOnOutsideClick)
  requestUserPreferences()
  requestDailyCapacity()
  bindLoadMoreObserver()
})

onBeforeUnmount(() => {
  document.removeEventListener('pointerdown', closeMenusOnOutsideClick)
  if (loadMoreObserver) {
    loadMoreObserver.disconnect()
    loadMoreObserver = null
  }
  if (detailAutoSave.timer) {
    window.clearTimeout(detailAutoSave.timer)
  }
  if (detailAutoSave.feedbackTimer) {
    window.clearTimeout(detailAutoSave.feedbackTimer)
  }
  if (timeAxisDrag.active) {
    stopTimeAxisTaskDrag()
  }
  stopResize()
})
</script>

<template>
  <main
    class="task-shell"
    :class="{
      'detail-collapsed': !selectedTask,
      'mobile-sidebar-open': mobileSidebarOpen,
    }"
    :style="{
      '--sidebar-width': `${sidebarWidth}px`,
      '--detail-width': `${detailWidth}px`,
    }"
  >
    <AppRail
      rail-class="task-rail"
      current-page="tasks"
      @navigate-home="handleSelectGlobalList"
      @open-today="emit('open-today')"
      @open-planning="emit('open-planning', '')"
      @open-settings="handleOpenSettings"
      @logout="emit('logout')"
    />

    <AppMobileTopbar
      current-page="tasks"
      :title="boardTitle"
      :subtitle="selectedScopeHint || (showCompleted ? '已完成任务' : '任务视图')"
      leading-label="清单"
      leading-icon="all"
      @leading-click="toggleMobileSidebar"
      @navigate-home="handleSelectGlobalList"
      @open-today="emit('open-today')"
      @open-planning="emit('open-planning', '')"
      @open-settings="handleOpenSettings"
      @logout="emit('logout')"
    />

    <aside
      class="task-sidebar"
      :class="{ expanded: mobileSidebarExpanded, dragging: mobileSidebarDrag.active }"
      :style="{ '--mobile-sidebar-drag-y': `${mobileSidebarDragY}px` }"
    >
      <div class="mobile-sidebar-sheet-head">
        <button
          type="button"
          class="mobile-sidebar-sheet-toggle"
          @click="toggleMobileSidebarExpanded"
          @pointerdown="startMobileSidebarResize"
          @pointermove="moveMobileSidebarResize"
          @pointerup="endMobileSidebarResize"
          @pointercancel="endMobileSidebarResize"
        >
          <span class="mobile-sidebar-sheet-grip" aria-hidden="true"></span>
          <strong>清单与分组</strong>
          <small>{{ mobileSidebarExpanded ? '收起' : '展开' }}</small>
        </button>
      </div>
      <div class="sidebar-shortcuts">
        <button
          v-if="inboxList"
          type="button"
          class="shortcut-item"
          :class="{ active: String(inboxList.id) === String(selectedListId) && !selectedTag && !showCompleted }"
          :style="getListColorStyle(inboxList)"
          @click="handleSelectList(String(inboxList.id))"
        >
          <span class="shortcut-meta">
            <AppIcon class="shortcut-icon" name="inbox" :size="14" />
            <span class="list-name-with-dot">
              <span class="list-color-dot"></span>
              <span>{{ getDisplayListName(inboxList) }}</span>
            </span>
          </span>
          <strong>{{ inboxList.pending_task_count }}</strong>
        </button>
        <button
          type="button"
          class="shortcut-item"
          :class="{ active: !selectedGroupId && !selectedListId && !selectedTag && !showCompleted && currentView === 'list' }"
          @click="handleSelectGlobalList"
        >
          <span class="shortcut-meta">
            <AppIcon class="shortcut-icon" name="all" :size="14" />
            <span>所有任务</span>
          </span>
          <strong>{{ globalPendingTaskCount }}</strong>
        </button>
        <button
          type="button"
          class="shortcut-item"
          :class="{ active: showCompleted && currentView === 'list' }"
          @click="handleSelectCompleted"
        >
          <span class="shortcut-meta">
            <AppIcon class="shortcut-icon" name="completed" :size="14" />
            <span>已完成</span>
          </span>
          <strong>{{ completedTaskCount }}</strong>
        </button>
      </div>

      <div class="sidebar-section sidebar-lists-section">
        <div class="sidebar-section-head">
          <p class="section-label">清单</p>
          <button type="button" class="section-add-button" :disabled="loading" @click="createGroup">＋</button>
        </div>
        <div v-if="groupCreatePopoverOpen" class="group-create-popover">
          <label class="group-create-field">
            <span>新建分组</span>
            <input
              v-model="groupCreateName"
              type="text"
              placeholder="输入分组名称"
              @keydown.enter.prevent="submitCreateGroup"
            />
          </label>
          <div class="group-create-actions">
            <button type="button" class="ghost-button compact" @click="closeCreateGroupPopover">取消</button>
            <button type="button" class="primary-button compact" :disabled="!groupCreateName.trim()" @click="submitCreateGroup">创建</button>
          </div>
        </div>
        <template v-for="group in groupedLists" :key="`group-${group.id}`">
          <article
            class="list-row list-group-row"
            :class="{ active: String(group.id) === String(selectedGroupId) && !selectedTag && !showCompleted }"
          >
            <div class="group-entry">
              <button type="button" class="group-fold-button" @click="toggleGroupCollapse(group.id)">
                {{ isGroupCollapsed(group.id) ? '›' : '⌄' }}
              </button>
              <button
                type="button"
                class="list-item group-item"
                :class="{
                  active: String(group.id) === String(selectedGroupId) && !selectedTag && !showCompleted,
                  pinned: group.is_pinned,
                }"
                @click="handleSelectListGroup(String(group.id))"
              >
                <span class="group-item-main">
                  <span>{{ group.name }}</span>
                  <AppIcon v-if="group.is_pinned" class="group-pin-icon" name="pin" :size="12" />
                </span>
                <strong>{{ group.pending_task_count }}</strong>
              </button>
            </div>
            <div class="list-menu-wrap">
              <button type="button" class="menu-trigger" @click.stop="toggleGroupMenu(group.id)">⋯</button>
              <div v-if="openGroupMenuId === group.id" class="list-menu">
                <button type="button" @click="addListToGroup(group)">添加清单</button>
                <button type="button" @click="renameGroup(group)">编辑</button>
                <button type="button" @click="togglePinGroup(group)">{{ group.is_pinned ? '取消顶置' : '顶置' }}</button>
                <button type="button" class="danger" @click="removeGroup(group)">解散</button>
              </div>
            </div>
          </article>
          <article
            v-if="!isGroupCollapsed(group.id)"
            v-for="list in group.lists"
            :key="list.id"
            class="list-row list-row-nested"
            :class="{ active: String(list.id) === String(selectedListId) && !selectedTag && !showCompleted }"
          >
            <button
              type="button"
              class="list-item"
              :class="{ active: String(list.id) === String(selectedListId) && !selectedTag && !showCompleted }"
              :style="getListColorStyle(list)"
              @click="handleSelectList(String(list.id))"
            >
              <span class="list-name-with-dot">
                <span class="list-color-dot"></span>
                <span>{{ getDisplayListName(list) }}</span>
              </span>
              <strong>{{ list.pending_task_count }}</strong>
            </button>
            <div class="list-menu-wrap">
              <button type="button" class="menu-trigger" @click.stop="toggleListMenu(list.id)">⋯</button>
              <div v-if="openListMenuId === list.id" class="list-menu">
                <button type="button" @click="renameList(list)">重命名</button>
                <button type="button" @click="assignListToGroup(list)">移动到分组</button>
                <button type="button" @click="removeListFromGroup(list)">移出分组</button>
                <button type="button" class="danger" @click="removeList(list)">删除清单</button>
              </div>
            </div>
          </article>
        </template>
        <article
          v-for="list in rootLists"
          :key="list.id"
          class="list-row"
          :class="{ active: String(list.id) === String(selectedListId) && !selectedTag && !showCompleted }"
        >
          <button
            type="button"
            class="list-item"
            :class="{ active: String(list.id) === String(selectedListId) && !selectedTag && !showCompleted }"
            :style="getListColorStyle(list)"
            @click="handleSelectList(String(list.id))"
          >
            <span class="list-name-with-dot">
              <span class="list-color-dot"></span>
              <span>{{ getDisplayListName(list) }}</span>
            </span>
            <strong>{{ list.pending_task_count }}</strong>
          </button>
          <div class="list-menu-wrap">
            <button type="button" class="menu-trigger" @click.stop="toggleListMenu(list.id)">⋯</button>
            <div v-if="openListMenuId === list.id" class="list-menu">
              <button type="button" @click="renameList(list)">重命名</button>
              <button type="button" @click="assignListToGroup(list)">移动到分组</button>
              <button type="button" class="danger" @click="removeList(list)">删除清单</button>
            </div>
          </div>
        </article>
      </div>

      <div class="sidebar-section">
        <div class="sidebar-section-head compact-head">
          <p class="section-label">标签</p>
          <button
            v-if="allTags.length > 5"
            type="button"
            class="sidebar-text-button"
            @click="sidebarTagsExpanded = !sidebarTagsExpanded"
          >
            {{ sidebarTagsExpanded ? '收起' : `更多 ${allTags.length - 5}` }}
          </button>
        </div>
        <div class="sidebar-tags">
          <button
            v-for="tag in visibleSidebarTags"
            :key="tag.name"
            type="button"
            class="tag-filter"
            :style="getTagStyle(tag.name)"
            :class="{ active: selectedTag === tag.name }"
            @click="handleSelectTag(tag.name)"
          >
            <span>#{{ tag.name }}</span>
            <strong>{{ tag.count }}</strong>
          </button>
          <p v-if="!allTags.length" class="sidebar-empty-tip">暂无标签</p>
        </div>
      </div>
    </aside>

    <button type="button" class="resize-handle resize-left" @pointerdown.prevent="startResize('sidebar', $event)"></button>

    <section class="task-board">
      <header class="board-header">
        <div>
          <p class="board-caption">任务</p>
          <h1>{{ boardTitle }}</h1>
          <p v-if="selectedScopeHint && !showCompleted && !selectedTag" class="board-subcaption">
            {{ selectedScopeHint }}
          </p>
        </div>
        <div class="board-focus-strip" aria-label="任务概览">
          <span
            v-for="item in boardFocusStats"
            :key="`board-focus-${item.label}`"
            class="board-focus-pill"
            :title="item.hint"
          >
            <strong>{{ item.value }}</strong>
            <small>{{ item.label }}</small>
          </span>
        </div>
        <div class="board-actions">
          <div v-if="!showCompleted" class="view-switch">
            <button type="button" :class="{ active: currentView === 'list' }" @click="currentView = 'list'">列表</button>
            <button type="button" :class="{ active: currentView === 'quadrant' }" @click="currentView = 'quadrant'">优先级看板</button>
            <button type="button" :class="{ active: currentView === 'calendar' }" @click="currentView = 'calendar'">日历</button>
          </div>
        </div>
      </header>

      <section v-if="dailyCapacity && !showCompleted" class="capacity-card" :class="{ overload: dailyCapacity.has_overload }">
        <div class="capacity-card-head">
          <div class="capacity-title-row">
            <p class="board-caption">今日容量</p>
            <div v-if="dailyCapacity.date" class="capacity-date-nav">
              <button type="button" class="capacity-nav-button" @click="shiftDailyCapacityDate(-1)">‹</button>
              <span class="capacity-date-label">{{ formatCapacityDateLabel(dailyCapacity.date) }}</span>
              <button type="button" class="capacity-nav-button" @click="shiftDailyCapacityDate(1)">›</button>
            </div>
          </div>
          <button type="button" class="ghost-button compact" @click="capacityDetailsOpen = !capacityDetailsOpen">
            {{ capacityDetailsOpen ? '隐藏详情' : '查看详情' }}
          </button>
          <div class="capacity-metric-row">
            <span>总 {{ formatCapacityValue(dailyCapacity.total_capacity_minutes) }}</span>
            <span>占用 {{ formatCapacityValue(dailyCapacity.occupied_minutes) }}</span>
            <span>剩余 {{ formatCapacityValue(dailyCapacity.remaining_minutes) }}</span>
          </div>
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
            v-for="marker in getDailyCapacityMarkers(dailyCapacity, pendingTasks)"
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
              <small v-if="getTaskTimeRangeLabel(marker.task)">{{ getTaskTimeRangeLabel(marker.task) }}</small>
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
      </section>

      <div v-if="canCreateTaskInCurrentContext" class="quick-entry composer-card desktop-quick-entry">
        <form class="quick-form" @submit.prevent="emit('create-task')">
          <input v-model="taskForm.title" type="text" placeholder="添加任务，例如：整理本周计划" />
          <button class="primary-button compact-button small-add-button" :disabled="loading || !taskForm.title">添加</button>
          <button type="button" class="ghost-button compact full-task-button" @click="openAdvancedModal">完整任务</button>
        </form>

        <div class="composer-tools">
          <button
            type="button"
            class="tool-chip"
            :class="{ active: openQuickPanel === 'schedule' || taskForm.start_at || taskForm.due_date }"
            @click="toggleQuickPanel('schedule')"
          >
              <span class="tool-chip-mark">时</span> 时间
          </button>
          <button
            type="button"
            class="tool-chip"
            :class="{ active: openQuickPanel === 'reminder' || taskForm.notify_enabled }"
            @click="toggleQuickPanel('reminder')"
          >
              <span class="tool-chip-mark">醒</span> 提醒
          </button>
          <button
            type="button"
            class="tool-chip"
            :class="{ active: openQuickPanel === 'duration' || taskForm.estimated_duration_minutes }"
            @click="toggleQuickPanel('duration')"
          >
              <span class="tool-chip-mark">长</span> 时长
          </button>
          <button
            type="button"
            class="tool-chip"
            :class="{ active: openQuickPanel === 'goal' || taskForm.weekly_goal_id }"
            @click="toggleQuickPanel('goal')"
          >
              <span class="tool-chip-mark">目</span> 周目标
          </button>
          <button
            type="button"
            class="tool-chip"
            :class="{ active: openQuickPanel === 'repeat' || taskForm.recurrence_rule }"
            @click="toggleQuickPanel('repeat')"
          >
              <span class="tool-chip-mark">复</span> 重复
          </button>
          <button
            type="button"
            class="tool-chip"
            :class="{ active: openQuickPanel === 'cleanup' || taskForm.auto_complete_on_overdue }"
            @click="toggleQuickPanel('cleanup')"
          >
              <span class="tool-chip-mark">清</span> 清理
          </button>
          <button
            type="button"
            class="tool-chip"
            :class="{ active: openQuickPanel === 'tags' || (taskForm.tags && taskForm.tags.length) }"
            @click="toggleQuickPanel('tags')"
          >
            <span>#</span> 标签
          </button>
          <label class="priority-select-wrap">
            <select
              v-model="taskForm.priority"
              class="priority-select compact-select"
              :class="getPrioritySelectClass(taskForm.priority)"
            >
              <option v-for="option in priorityOptions" :key="option.value" :value="option.value">
                {{ option.label }}优先级
              </option>
            </select>
          </label>
        </div>

        <div v-if="openQuickPanel" class="composer-panel">
          <template v-if="openQuickPanel === 'schedule'">
            <div class="schedule-row">
              <label class="mini-field schedule-mini-field">
                <span>开始</span>
                <input v-model="taskForm.start_at" type="datetime-local" />
              </label>
              <label class="mini-field schedule-mini-field">
                <span>截止</span>
                <input v-model="taskForm.due_date" type="datetime-local" />
              </label>
            </div>
          </template>

          <template v-else-if="openQuickPanel === 'duration'">
            <div class="schedule-row">
              <label class="mini-field schedule-mini-field">
                <span>预计时长</span>
                <input v-model="taskForm.estimated_duration_minutes" type="number" min="1" step="5" placeholder="分钟" />
              </label>
            </div>
          </template>

          <template v-else-if="openQuickPanel === 'goal'">
            <div class="schedule-row">
              <label class="mini-field schedule-mini-field">
                <span>周目标</span>
                <select v-model="taskForm.weekly_goal_id">
                  <option value="">暂不关联</option>
                  <option v-for="goal in weeklyGoals" :key="`inline-goal-${goal.id}`" :value="String(goal.id)">
                    {{ goal.title }}
                  </option>
                </select>
              </label>
            </div>
          </template>

          <template v-else-if="openQuickPanel === 'reminder'">
            <div class="quick-reminder-panel">
              <div class="reminder-topline">
                <label class="inline-check">
                  <input v-model="taskForm.notify_enabled" type="checkbox" @change="ensureNotifyChannels(taskForm)" />
                  <span>{{ taskForm.notify_enabled ? '已开启提醒' : '不提醒' }}</span>
                </label>
              </div>
              <template v-if="taskForm.notify_enabled">
                <div class="reminder-inline-row">
                  <div class="notify-multi-select">
                    <button type="button" class="notify-select-trigger" @click="toggleNotifyDropdown('quick')">
                      {{ getNotifySummary(taskForm) }}
                    </button>
                    <div v-if="openNotifyDropdown === 'quick'" class="notify-select-menu">
                      <button
                        v-for="provider in enabledNotifyProviders"
                        :key="`quick-notify-${provider.value}`"
                        type="button"
                        class="notify-select-item"
                        :class="{ active: hasNotifyChannel(taskForm, provider.value) }"
                        @click="toggleNotifyChannel(taskForm, provider.value)"
                      >
                        <span>{{ provider.icon }} {{ provider.label }}</span>
                        <strong>{{ hasNotifyChannel(taskForm, provider.value) ? '✓' : '' }}</strong>
                      </button>
                    </div>
                  </div>
                  <input
                    v-model="taskForm.notify_offset_minutes"
                    class="inline-offset-input"
                    type="number"
                    min="0"
                    max="30"
                    step="1"
                  />
                  <span class="time-value">分钟前</span>
                </div>
                <p v-if="!enabledNotifyProviders.length" class="notify-channel-empty">请先到设置页启用至少一个通知组件。</p>
              </template>
            </div>
          </template>

          <template v-else-if="openQuickPanel === 'cleanup'">
            <div class="quick-reminder-panel">
              <div class="reminder-topline">
                <label class="inline-check">
                  <input v-model="taskForm.auto_complete_on_overdue" type="checkbox" />
                  <span>{{ taskForm.auto_complete_on_overdue ? '过期后自动完成' : '过期后保留任务' }}</span>
                </label>
              </div>
            </div>
          </template>

          <template v-else-if="openQuickPanel === 'repeat'">
            <div class="quick-repeat-panel">
              <div class="repeat-row">
                <div class="repeat-strip">
                  <button
                    v-for="option in recurrenceOptions"
                    :key="option.value || 'none'"
                    type="button"
                    class="repeat-chip"
                    :class="{ active: taskForm.recurrence_rule === option.value }"
                    @click="taskForm.recurrence_rule = option.value"
                  >
                    <span>{{ option.label }}</span>
                  </button>
                </div>
                <div v-if="taskForm.recurrence_rule" class="repeat-advanced-inline">
                  <label class="mini-field repeat-mini-field">
                    <span>间隔</span>
                    <input v-model="taskForm.recurrence_interval" type="number" min="1" step="1" />
                  </label>
                  <label class="mini-field repeat-mini-field">
                    <span>截止</span>
                    <input v-model="taskForm.recurrence_end_at" type="datetime-local" />
                  </label>
                </div>
              </div>
            </div>
          </template>

          <template v-else-if="openQuickPanel === 'tags'">
            <div class="tag-editor">
              <div v-if="taskForm.tags && taskForm.tags.length" class="tag-chip-list">
                <button
                  v-for="tag in taskForm.tags"
                  :key="`quick-${tag}`"
                  type="button"
                  class="tag-chip editable"
                  :style="getTagStyle(tag)"
                  @click="removeTag(taskForm.tags, tag)"
                >
                  <span>#{{ tag }}</span>
                  <strong>×</strong>
                </button>
              </div>
              <div class="tag-input-wrap">
                <input
                  v-model="quickTagInput"
                  class="tag-input"
                  type="text"
                  placeholder="输入标签后回车，例如 work"
                  @keydown.enter.prevent="commitQuickTag"
                />
                <div v-if="getTagSuggestions(quickTagInput, taskForm.tags).length" class="tag-suggestion-menu">
                  <button
                    v-for="tag in getTagSuggestions(quickTagInput, taskForm.tags)"
                    :key="`quick-suggest-${tag.name}`"
                    type="button"
                    class="tag-suggestion-item"
                    :style="getTagStyle(tag.name)"
                    @click="addTag(taskForm.tags, tag.name); quickTagInput = ''"
                  >
                    #{{ tag.name }}
                  </button>
                </div>
              </div>
            </div>
          </template>
        </div>
      </div>

      <button
        v-if="canCreateTaskInCurrentContext"
        type="button"
        class="mobile-fab"
        aria-label="新建任务"
        @click="openAdvancedModal"
      >
        <AppIcon name="plus" :size="20" />
      </button>

      <p v-if="message" class="feedback success slim">{{ message }}</p>
      <p v-if="error" class="feedback error slim">{{ error }}</p>
      <div v-if="showBoardSearch" class="board-filter-bar">
        <label class="board-search-field">
          <span class="board-search-icon">⌕</span>
          <input v-model="searchFilters.keyword" type="text" placeholder="搜索标题、描述、清单、标签" />
        </label>
        <button
          type="button"
          class="board-filter-trigger"
          :class="{ active: activeMetadataFilterCount }"
          title="条件筛选"
          aria-label="条件筛选"
          @click="metadataSearchOpen = true"
        >
          <AppIcon name="filter" :size="16" />
          <strong v-if="activeMetadataFilterCount">{{ activeMetadataFilterCount }}</strong>
        </button>
      </div>
      <div v-if="showBoardSearch && hasActiveSearchFilters" class="task-search-summary">
        <span>{{ searchResultSummary }}</span>
        <button type="button" class="ghost-button compact" @click="resetSearchFilters">清空筛选</button>
      </div>

      <div v-if="showEmptyGroupState" class="board-empty-state">
        <h3>该分组下还没有清单</h3>
        <p>先在这个分组里添加清单，再查看任务或创建任务。</p>
      </div>

      <template v-else-if="currentView === 'list'">
        <div class="task-group">
          <div class="group-head">
            <h3>{{ showCompleted ? '已完成' : '待办' }}</h3>
            <span>{{ showCompleted ? completedTasks.length : pendingTasks.length }}</span>
          </div>
          <div
            v-if="showCompleted ? completedTasks.length : pendingTasks.length"
            :class="shouldGroupTasksByDate ? 'task-date-groups' : 'tick-list'"
          >
            <template v-if="shouldGroupTasksByDate">
              <section
                v-for="group in (showCompleted ? completedTaskGroups : pendingTaskGroups)"
                :key="group.key"
                class="task-date-group"
              >
                <div class="task-date-group-head">
                  <h4>{{ group.label }}</h4>
                  <span>{{ group.tasks.length }}</span>
                </div>
                <div class="tick-list">
                  <article
                    v-for="task in group.tasks"
                    :key="task.id"
                    class="tick-row"
                    :class="{
                      done: showCompleted,
                      selected: String(task.id) === String(selectedTask?.id || ''),
                      completing: isCompletingTask(task.id),
                      'swipe-open': isMobileRowActionsOpen(task.id),
                    }"
                    :style="getTaskListColorStyle(task)"
                  >
                    <div class="mobile-swipe-actions mobile-swipe-actions-left">
                      <button type="button" class="swipe-action swipe-action-complete" @click.stop="handleToggleTask(task)">
                        {{ showCompleted ? '重开' : '完成' }}
                      </button>
                    </div>
                    <div class="mobile-swipe-actions mobile-swipe-actions-right">
                      <button
                        v-if="!showCompleted"
                        type="button"
                        class="swipe-action swipe-action-postpone"
                        @click.stop="promptPostponeTask(task); resetMobileRowSwipe()"
                      >
                        延期
                      </button>
                      <button
                        v-if="!showCompleted && lists.length > 1"
                        type="button"
                        class="swipe-action swipe-action-move"
                        @click.stop="promptMoveTask(task); resetMobileRowSwipe()"
                      >
                        移动
                      </button>
                      <button type="button" class="swipe-action swipe-action-delete" @click.stop="removeTask(task); resetMobileRowSwipe()">
                        删除
                      </button>
                    </div>
                    <div
                      class="tick-row-card"
                      :style="{ transform: `translateX(${getMobileRowOffset(task.id)}px)` }"
                      @pointerdown="startMobileRowSwipe(task.id, $event)"
                      @pointermove="moveMobileRowSwipe(task.id, $event)"
                      @pointerup="endMobileRowSwipe(task, $event)"
                      @pointercancel="endMobileRowSwipe(task, $event)"
                      @click="handleTaskRowClick(task.id)"
                    >
                      <button
                        type="button"
                        class="check-circle"
                        :class="{ checked: showCompleted }"
                        @click.stop="handleToggleTask(task)"
                      >
                        {{ showCompleted ? '✓' : '' }}
                      </button>
                      <span
                        v-if="!showCompleted"
                        class="task-row-status"
                        :class="`meta-status-${getTaskStatusMeta(task.status).tone}`"
                      >
                        {{ getTaskStatusMeta(task.status).label }}
                      </span>
                      <div class="tick-main">
                        <strong><span class="task-id-inline">{{ getTaskIdLabel(task) }}</span>{{ task.title }}</strong>
                        <p>{{ showCompleted ? formatDate(task.completed_at) : (task.description || '未填写描述') }}</p>
                      </div>
                      <div class="tick-meta">
                        <span
                          v-for="item in getTaskRowMetaItems(task)"
                          :key="`row-meta-${task.id}-${item.key}`"
                          class="meta-badge"
                          :class="item.className"
                          :style="item.style || null"
                        >
                          {{ item.label }}
                        </span>
                        <button type="button" class="row-menu-trigger" @click.stop="toggleTaskMenu(task.id)">⋯</button>
                        <div
                          v-if="openTaskMenuId === task.id"
                          class="task-menu"
                          :class="{ 'task-menu-up': showCompleted }"
                          @click.stop
                        >
                          <button type="button" @click="openTask(task.id)">查看详情</button>
                          <button v-if="!showCompleted" type="button" @click="emit('toggle-pin-task', task); openTaskMenuId = null">
                            {{ task.is_pinned ? '取消置顶' : '置顶任务' }}
                          </button>
                          <button v-if="!showCompleted" type="button" @click="promptPostponeTask(task)">
                            延期任务
                          </button>
                          <button v-if="!showCompleted && lists.length > 1" type="button" @click="promptMoveTask(task)">
                            移动任务
                          </button>
                          <button v-if="!showCompleted" type="button" @click="toggleOverdueCleanup(task)">
                            {{ task.auto_complete_on_overdue ? '关闭过期清理' : '开启过期清理' }}
                          </button>
                          <button type="button" @click="handleToggleTask(task)">
                            {{ showCompleted ? '重新打开' : '标记完成' }}
                          </button>
                          <button type="button" class="danger" @click="removeTask(task)">删除任务</button>
                        </div>
                      </div>
                    </div>
                  </article>
                </div>
              </section>
            </template>
            <template v-else>
              <article
                v-for="task in (showCompleted ? completedTasks : pendingTasks)"
                :key="task.id"
                class="tick-row"
                :class="{
                  done: showCompleted,
                  selected: String(task.id) === String(selectedTask?.id || ''),
                  completing: isCompletingTask(task.id),
                  'swipe-open': isMobileRowActionsOpen(task.id),
                }"
                :style="getTaskListColorStyle(task)"
              >
                <div class="mobile-swipe-actions mobile-swipe-actions-left">
                  <button type="button" class="swipe-action swipe-action-complete" @click.stop="handleToggleTask(task)">
                    {{ showCompleted ? '重开' : '完成' }}
                  </button>
                </div>
                <div class="mobile-swipe-actions mobile-swipe-actions-right">
                  <button
                    v-if="!showCompleted"
                    type="button"
                    class="swipe-action swipe-action-postpone"
                    @click.stop="promptPostponeTask(task); resetMobileRowSwipe()"
                  >
                    延期
                  </button>
                  <button
                    v-if="!showCompleted && lists.length > 1"
                    type="button"
                    class="swipe-action swipe-action-move"
                    @click.stop="promptMoveTask(task); resetMobileRowSwipe()"
                  >
                    移动
                  </button>
                  <button type="button" class="swipe-action swipe-action-delete" @click.stop="removeTask(task); resetMobileRowSwipe()">
                    删除
                  </button>
                </div>
                <div
                  class="tick-row-card"
                  :style="{ transform: `translateX(${getMobileRowOffset(task.id)}px)` }"
                  @pointerdown="startMobileRowSwipe(task.id, $event)"
                  @pointermove="moveMobileRowSwipe(task.id, $event)"
                  @pointerup="endMobileRowSwipe(task, $event)"
                  @pointercancel="endMobileRowSwipe(task, $event)"
                  @click="handleTaskRowClick(task.id)"
                >
                  <button
                    type="button"
                    class="check-circle"
                    :class="{ checked: showCompleted }"
                    @click.stop="handleToggleTask(task)"
                  >
                    {{ showCompleted ? '✓' : '' }}
                  </button>
                  <span
                    v-if="!showCompleted"
                    class="task-row-status"
                    :class="`meta-status-${getTaskStatusMeta(task.status).tone}`"
                  >
                    {{ getTaskStatusMeta(task.status).label }}
                  </span>
                  <div class="tick-main">
                    <strong><span class="task-id-inline">{{ getTaskIdLabel(task) }}</span>{{ task.title }}</strong>
                    <p>{{ showCompleted ? formatDate(task.completed_at) : (task.description || '未填写描述') }}</p>
                  </div>
                  <div class="tick-meta">
                    <span
                      v-for="item in getTaskRowMetaItems(task)"
                      :key="`row-meta-${task.id}-${item.key}`"
                      class="meta-badge"
                      :class="item.className"
                      :style="item.style || null"
                    >
                      {{ item.label }}
                    </span>
                    <button type="button" class="row-menu-trigger" @click.stop="toggleTaskMenu(task.id)">⋯</button>
                    <div
                      v-if="openTaskMenuId === task.id"
                      class="task-menu"
                      :class="{ 'task-menu-up': showCompleted }"
                      @click.stop
                    >
                      <button type="button" @click="openTask(task.id)">查看详情</button>
                      <button v-if="!showCompleted" type="button" @click="emit('toggle-pin-task', task); openTaskMenuId = null">
                        {{ task.is_pinned ? '取消置顶' : '置顶任务' }}
                      </button>
                      <button v-if="!showCompleted" type="button" @click="promptPostponeTask(task)">
                        延期任务
                      </button>
                      <button v-if="!showCompleted && lists.length > 1" type="button" @click="promptMoveTask(task)">
                        移动任务
                      </button>
                      <button v-if="!showCompleted" type="button" @click="toggleOverdueCleanup(task)">
                        {{ task.auto_complete_on_overdue ? '关闭过期清理' : '开启过期清理' }}
                      </button>
                      <button type="button" @click="handleToggleTask(task)">
                        {{ showCompleted ? '重新打开' : '标记完成' }}
                      </button>
                      <button type="button" class="danger" @click="removeTask(task)">删除任务</button>
                    </div>
                  </div>
                </div>
              </article>
            </template>
          </div>
          <div v-else class="empty-state-card task-empty-card">
            <strong>{{ showCompleted ? '还没有完成记录' : '这里已经清空' }}</strong>
            <p>{{ showCompleted ? '完成任务后会沉淀在这里，便于复盘。' : '可以从快速捕获添加下一件事，或切换到其他清单继续整理。' }}</p>
            <button v-if="!showCompleted && canCreateTaskInCurrentContext" type="button" class="primary-button compact" @click="openAdvancedModal">创建完整任务</button>
          </div>
        </div>
      </template>

      <section v-else-if="currentView === 'quadrant'" class="quadrant-board">
        <article
          v-for="quadrantKey in ['high', 'medium', 'low']"
          :key="quadrantKey"
          class="quadrant-card"
          :class="[
            `quadrant-${quadrantMeta[quadrantKey].tone}`,
            { 'drag-over': dragOverQuadrant === quadrantKey },
          ]"
          @dragover="onQuadrantDragOver(quadrantKey, $event)"
          @dragleave="dragOverQuadrant = ''"
          @drop="onQuadrantDrop(quadrantKey, $event)"
        >
          <div class="quadrant-head">
            <h3>{{ quadrantMeta[quadrantKey].title }}</h3>
            <span>{{ quadrantGroups[quadrantKey].length }}</span>
          </div>

          <div v-if="quadrantGroups[quadrantKey].length" class="quadrant-list">
            <article
              v-for="task in quadrantGroups[quadrantKey]"
              :key="task.id"
              class="quadrant-item"
              :class="{
                selected: String(task.id) === String(selectedTask?.id || ''),
                completing: isCompletingTask(task.id),
              }"
              :style="getTaskListColorStyle(task)"
              draggable="true"
              @dragstart="onQuadrantDragStart(task, $event)"
              @click="emit('select-task', task.id)"
            >
              <div class="quadrant-item-top">
                <button
                  type="button"
                  class="check-circle"
                  @click.stop="handleToggleTask(task)"
                ></button>
                <strong><span class="task-id-inline">{{ getTaskIdLabel(task) }}</span>{{ task.title }}</strong>
              </div>
              <p>{{ task.description || '未填写描述' }}</p>
              <div v-if="getTaskSourceLabel(task)" class="quadrant-source-line">来源 {{ getTaskSourceLabel(task) }}</div>
              <div class="quadrant-item-meta">
                <span v-if="task.due_date">{{ formatDate(task.due_date) }}</span>
              </div>
            </article>
          </div>

          <p v-else class="empty-text quadrant-empty">拖动任务到这里</p>
        </article>
      </section>

      <section v-else class="calendar-board">
        <div class="calendar-toolbar">
          <div class="calendar-mode-switch">
            <button
              v-for="option in calendarModeOptions"
              :key="option.value"
              type="button"
              :class="{ active: calendarMode === option.value }"
              @click="calendarMode = option.value"
            >
              {{ option.label }}
            </button>
          </div>
          <div class="calendar-nav">
            <button type="button" class="ghost-button compact" @click="navigateCalendar(-1)">上一段</button>
            <span>{{ calendarHeaderLabel }}</span>
            <button type="button" class="ghost-button compact" @click="navigateCalendar(1)">下一段</button>
            <button type="button" class="ghost-button compact" @click="resetCalendarToToday">今天</button>
          </div>
        </div>

        <p v-if="calendarLoading && calendarUsesBackend" class="settings-inline-note">正在加载日历...</p>

        <template v-if="calendarMode === 'log'">
          <div v-if="logGroups.length" class="calendar-log">
            <section v-for="group in logGroups" :key="group.date" class="log-group">
              <div class="log-group-head">
                <h3>{{ formatDateLabel(group.date) }}</h3>
                <span>{{ group.items.length }}</span>
              </div>
              <article
                v-for="task in group.items"
                :key="task.id"
                class="log-item"
                :style="getTaskListColorStyle(task)"
                @click="emit('select-task', task.id)"
              >
                <div>
                  <strong><span class="task-id-inline">{{ getTaskIdLabel(task) }}</span>{{ task.title }}</strong>
                  <p>{{ task.description || '未填写描述' }}</p>
                </div>
                <span>{{ formatDateTimeShort(getTaskCalendarSource(task)) }}</span>
              </article>
            </section>
          </div>
          <p v-else class="empty-text">当前没有已排期任务。</p>
          <section v-if="unscheduledTasks.length" class="unscheduled-panel">
            <div class="log-group-head">
              <h3>未安排时间</h3>
              <span>{{ unscheduledTasks.length }}</span>
            </div>
            <div class="unscheduled-list">
              <button
                v-for="task in unscheduledTasks"
                :key="task.id"
                type="button"
                class="unscheduled-chip"
                :style="getTaskListColorStyle(task)"
                @click="emit('select-task', task.id)"
              >
                {{ getTaskIdLabel(task) }} {{ task.title }}
              </button>
            </div>
          </section>
        </template>

        <template v-else>
          <div
            v-if="isTimeAxisCalendar"
            class="time-axis-shell"
            :class="{
              week: calendarMode === 'week',
              three: calendarMode === 'three-day',
              day: calendarMode === 'day',
            }"
          >
            <div class="time-axis-column">
              <div class="time-axis-head"></div>
              <div class="time-axis-slots">
                <div v-for="slot in calendarTimeSlots" :key="slot.key" class="time-axis-slot">
                  <span>{{ slot.label }}</span>
                </div>
              </div>
            </div>
            <article
              v-for="day in timeAxisDays"
              :key="day.key"
              class="time-axis-day"
              :class="{ today: day.isToday }"
              :data-time-axis-day-key="day.key"
              @dragover="onCalendarDayDragOver"
              @drop="onCalendarDayDrop(day.key, $event)"
            >
              <div class="calendar-day-head time-axis-day-head">
                <strong>{{ formatDateLabel(day.key) }}</strong>
                <div class="calendar-day-head-actions">
                  <span>{{ day.tasks.length }}</span>
                  <button
                    v-if="selectedListId"
                    type="button"
                    class="calendar-day-add"
                    @click="openCalendarTaskModal(day.key)"
                  >
                    ＋
                  </button>
                </div>
              </div>
              <div class="time-axis-grid">
                <div v-for="slot in calendarTimeSlots" :key="`${day.key}-${slot.key}`" class="time-axis-grid-line"></div>
                <div
                  v-if="timeAxisDrag.active && day.key === timeAxisDrag.dayKey"
                  class="time-axis-snap-line"
                  :style="{ top: `${timeAxisDrag.currentTop}px` }"
                >
                  <span>{{ formatCalendarDragTime(timeAxisDrag.currentTop) }}</span>
                </div>
                <article
                  v-for="layout in day.layouts"
                  :key="`${day.key}-task-${layout.task.id}`"
                  class="time-axis-task"
                  :class="[
                    { dragging: layout.isDragging },
                    `density-${getTimeAxisTaskDensity(layout)}`,
                  ]"
                  :style="{
                    ...getTaskListColorStyle(layout.task),
                    top: `${layout.top}px`,
                    height: `${layout.height}px`,
                    left: layout.left,
                    width: layout.width,
                  }"
                  @pointerdown.stop.prevent="startTimeAxisTaskDrag(layout, day.key, $event)"
                >
                  <span
                    class="time-axis-task-handle top"
                    @pointerdown.stop.prevent="startTimeAxisTaskDrag(layout, day.key, $event, 'resize-start')"
                  ></span>
                  <span class="time-axis-task-title">{{ getTaskIdLabel(layout.task) }} {{ layout.task.title }}</span>
                  <small v-if="getTimeAxisTaskTimeLabel(layout.task, getTimeAxisTaskDensity(layout))">
                    {{ getTimeAxisTaskTimeLabel(layout.task, getTimeAxisTaskDensity(layout)) }}
                  </small>
                  <div
                    v-if="getTimeAxisTaskExtraMeta(layout.task, getTimeAxisTaskDensity(layout)).length"
                    class="time-axis-task-meta"
                  >
                    <span
                      v-for="item in getTimeAxisTaskExtraMeta(layout.task, getTimeAxisTaskDensity(layout))"
                      :key="`${layout.task.id}-${item.type}-${item.label}`"
                      :class="[`meta-${item.type}`, getTimeAxisTaskMetaClass(item, layout.task)]"
                    >
                      {{ item.label }}
                    </span>
                  </div>
                  <p
                    v-if="getTimeAxisTaskDescription(layout.task, getTimeAxisTaskDensity(layout))"
                    class="time-axis-task-desc"
                  >
                    {{ getTimeAxisTaskDescription(layout.task, getTimeAxisTaskDensity(layout)) }}
                  </p>
                  <span
                    class="time-axis-task-handle bottom"
                    @pointerdown.stop.prevent="startTimeAxisTaskDrag(layout, day.key, $event, 'resize-end')"
                  ></span>
                </article>
              </div>
            </article>
          </div>
          <div
            v-else
            class="calendar-grid"
            :class="{
              month: calendarMode === 'month',
              week: calendarMode === 'week',
              three: calendarMode === 'three-day',
              day: calendarMode === 'day',
            }"
          >
            <article
              v-for="day in visibleCalendarDays"
              :key="day.key"
              class="calendar-day"
              :class="{ muted: !day.isCurrentMonth && calendarMode === 'month', today: day.isToday }"
              @dragover="onCalendarDayDragOver"
              @drop="onCalendarDayDrop(day.key, $event)"
            >
              <div class="calendar-day-head">
                <strong>{{ formatDateLabel(day.key) }}</strong>
                <div class="calendar-day-head-actions">
                  <span>{{ day.tasks.length }}</span>
                  <button
                    v-if="selectedListId"
                    type="button"
                    class="calendar-day-add"
                    @click="openCalendarTaskModal(day.key)"
                  >
                    ＋
                  </button>
                </div>
              </div>
              <div v-if="day.tasks.length" class="calendar-day-list">
                <button
                  v-for="task in day.tasks"
                  :key="task.id"
                  type="button"
                  class="calendar-task"
                  :style="getTaskListColorStyle(task)"
                  draggable="true"
                  @dragstart="onCalendarTaskDragStart(task, $event)"
                  @dragend="onCalendarTaskDragEnd"
                  @click="openTaskFromCalendar(task.id)"
                >
                  <span>{{ getTaskIdLabel(task) }} {{ task.title }}</span>
                  <small>{{ formatDateTimeShort(getTaskCalendarSource(task)) }}</small>
                </button>
              </div>
              <p v-else class="calendar-empty">暂无任务</p>
            </article>
          </div>
        </template>
      </section>

      <div
        v-if="hasMoreTasks"
        ref="loadMoreSentinel"
        class="task-feed-sentinel"
      >
        <button
          type="button"
          class="task-feed-more-link"
          :disabled="loadingMoreTasks"
          @click="emitLoadMoreTasks"
        >
          {{ loadingMoreTasks ? '正在加载更多任务...' : '加载更多历史任务' }}
        </button>
      </div>
    </section>

    <button
      v-if="selectedTask"
      type="button"
      class="resize-handle resize-right"
      @pointerdown.prevent="startResize('detail', $event)"
    ></button>

    <div
      v-if="selectedTask"
      class="mobile-detail-scrim"
      @click="emit('close-task-detail')"
    ></div>

    <aside
      class="task-detail"
      :class="{ 'mobile-dragging': mobileDetailDrag.active }"
      :style="{ '--mobile-detail-drag-y': `${mobileDetailDragY}px` }"
    >
      <template v-if="selectedTask">
        <div class="detail-head">
          <button
            type="button"
            class="detail-sheet-drag"
            aria-label="下滑关闭详情"
            @pointerdown="startMobileDetailDismiss"
            @pointermove="moveMobileDetailDismiss"
            @pointerup="endMobileDetailDismiss"
            @pointercancel="endMobileDetailDismiss"
          >
            <span class="detail-sheet-handle" aria-hidden="true"></span>
          </button>
          <div class="detail-title-row">
            <button
              type="button"
              class="check-circle"
              :class="{ checked: selectedTask.status === 'completed', completing: isCompletingTask(selectedTask.id) }"
              @click="handleToggleTask(selectedTask)"
            >
              {{ selectedTask.status === 'completed' ? '✓' : '' }}
            </button>
            <div class="detail-title-stack">
              <h2>{{ selectedTask.title }}</h2>
              <p v-if="selectedTask.source?.label" class="task-source-caption">来源：{{ selectedTask.source.label }}</p>
            </div>
            <span v-if="detailAutoSave.feedbackVisible" class="detail-update-badge" aria-label="已同步">↻</span>
          </div>
          <button type="button" class="ghost-button compact" @click="emit('close-task-detail')">收起</button>
        </div>

        <section class="detail-section-card">
          <button type="button" class="detail-section-toggle" @click="toggleDetailSection('summary')">
            <span>状态与操作</span>
            <strong>{{ isDetailSectionExpanded('summary') ? '收起' : '展开' }}</strong>
          </button>
          <div v-if="isDetailSectionExpanded('summary')" class="detail-section-body">
            <div class="detail-block">
              <span class="detail-label">任务状态</span>
              <div class="detail-status-display">
                <span
                  class="status-pill"
                  :class="`status-${getTaskStatusMeta(selectedTask.status).tone}`"
                >
                  {{ getTaskStatusMeta(selectedTask.status).icon }} {{ getTaskStatusMeta(selectedTask.status).label }}
                </span>
              </div>
            </div>

            <div class="detail-block">
              <span class="detail-label">任务操作</span>
              <div class="status-strip">
                <button
                  type="button"
                  class="status-chip"
                  :class="{ active: selectedTask.status === 'completed' }"
                  @click="selectedTask.status !== 'completed' && handleToggleTask(selectedTask)"
                >
                  已完成
                </button>
                <button
                  v-if="selectedTask.status !== 'completed'"
                  type="button"
                  class="status-chip"
                  @click="promptPostponeTask(selectedTask)"
                >
                  ↗ 延期
                </button>
                <button
                  v-if="selectedTask.status !== 'completed' && lists.length > 1"
                  type="button"
                  class="status-chip"
                  @click="promptMoveTask(selectedTask)"
                >
                  ⇄ 移动
                </button>
              </div>
            </div>
          </div>
        </section>

        <section class="detail-section-card">
          <button type="button" class="detail-section-toggle" @click="toggleDetailSection('basics')">
            <span>基本信息</span>
            <strong>{{ isDetailSectionExpanded('basics') ? '收起' : '展开' }}</strong>
          </button>
          <div v-if="isDetailSectionExpanded('basics')" class="detail-section-body">
            <div class="detail-block">
              <span class="detail-label">任务标题</span>
              <input v-model="detailForm.title" type="text" placeholder="任务标题" />
            </div>

            <div class="detail-block">
              <span class="detail-label">任务描述</span>
              <textarea v-model="detailForm.description" rows="4" placeholder="描述任务背景和说明"></textarea>
            </div>

            <div class="detail-block">
              <select
                v-model="detailForm.priority"
                class="priority-select"
                :class="getPrioritySelectClass(detailForm.priority)"
              >
                <option v-for="option in priorityOptions" :key="option.value" :value="option.value">
                  {{ option.label }}优先级
                </option>
              </select>
            </div>

            <div class="detail-block">
              <span class="detail-label">所属周目标</span>
              <select v-model="detailForm.weekly_goal_id">
                <option value="">暂不关联</option>
                <option v-for="goal in weeklyGoals" :key="`detail-goal-${goal.id}`" :value="String(goal.id)">
                  {{ goal.title }}
                </option>
              </select>
            </div>

            <div class="detail-block">
              <span class="detail-label">预计时长</span>
              <input v-model="detailForm.estimated_duration_minutes" type="number" min="1" step="5" placeholder="分钟" />
            </div>
          </div>
        </section>

        <section class="detail-section-card">
          <button type="button" class="detail-section-toggle" @click="toggleDetailSection('schedule')">
            <span>时间与提醒</span>
            <strong>{{ isDetailSectionExpanded('schedule') ? '收起' : '展开' }}</strong>
          </button>
          <div v-if="isDetailSectionExpanded('schedule')" class="detail-section-body">
            <div class="detail-time-list">
              <label class="detail-time-row">
                <span class="time-icon">时</span>
                <span class="time-label">开始</span>
                <input v-model="detailForm.start_at" class="inline-time-input" type="datetime-local" step="60" />
              </label>
              <label class="detail-time-row">
                <span class="time-icon">🗓</span>
                <span class="time-label">截止</span>
                <input v-model="detailForm.due_date" class="inline-time-input" type="datetime-local" step="60" />
              </label>
              <div class="detail-time-row">
                <span class="time-icon">清</span>
                <span class="time-label">清理</span>
                <label class="inline-check">
                  <input v-model="detailForm.auto_complete_on_overdue" type="checkbox" />
                  <span>{{ detailForm.auto_complete_on_overdue ? '过期自动完成' : '关闭' }}</span>
                </label>
              </div>
              <div class="detail-time-row detail-time-row-top">
                <span class="time-icon">醒</span>
                <span class="time-label">提醒</span>
                <div class="inline-reminder-editor">
                  <label class="inline-check reminder-toggle-row">
                    <input v-model="detailForm.notify_enabled" type="checkbox" @change="ensureNotifyChannels(detailForm)" />
                    <span>{{ detailForm.notify_enabled ? '已开启' : '不提醒' }}</span>
                  </label>
                  <template v-if="detailForm.notify_enabled">
                    <div class="notify-multi-select reminder-select-row">
                      <button type="button" class="notify-select-trigger" @click="toggleNotifyDropdown('detail')">
                        {{ getNotifySummary(detailForm) }}
                      </button>
                      <div v-if="openNotifyDropdown === 'detail'" class="notify-select-menu">
                        <button
                          v-for="provider in enabledNotifyProviders"
                          :key="`detail-notify-${provider.value}`"
                          type="button"
                          class="notify-select-item"
                          :class="{ active: hasNotifyChannel(detailForm, provider.value) }"
                          @click="toggleNotifyChannel(detailForm, provider.value)"
                        >
                          <span>{{ provider.icon }} {{ provider.label }}</span>
                          <strong>{{ hasNotifyChannel(detailForm, provider.value) ? '✓' : '' }}</strong>
                        </button>
                      </div>
                    </div>
                    <div class="reminder-offset-row">
                      <input
                        v-model="detailForm.notify_offset_minutes"
                        class="inline-offset-input"
                        type="number"
                        min="0"
                        max="30"
                        step="1"
                      />
                      <span class="time-value">分钟前</span>
                    </div>
                    <p v-if="!enabledNotifyProviders.length" class="notify-channel-empty">请先到设置页启用至少一个通知组件。</p>
                  </template>
                </div>
              </div>
              <div class="detail-time-row static detail-repeat-row">
                <span class="time-icon">复</span>
                <span class="time-label">重复</span>
                <div class="detail-repeat-stack">
                  <div class="detail-repeat-topline">
                    <select v-model="detailForm.recurrence_rule" class="repeat-select">
                      <option v-for="option in recurrenceOptions" :key="option.value || 'none'" :value="option.value">
                        {{ option.label }}
                      </option>
                    </select>
                  </div>
                  <template v-if="detailForm.recurrence_rule">
                    <div class="detail-repeat-editor">
                      <label class="repeat-inline-field">
                        <span>间隔</span>
                        <input v-model="detailForm.recurrence_interval" type="number" min="1" step="1" />
                      </label>
                      <label class="repeat-inline-field repeat-end-field">
                        <span>截止时间</span>
                        <input v-model="detailForm.recurrence_end_at" type="datetime-local" />
                      </label>
                      <label v-if="detailForm.recurrence_rule === 'weekly'" class="repeat-inline-field repeat-days-field">
                        <span>重复日</span>
                        <input
                          v-model="detailForm.recurrence_days_text"
                          class="repeat-days-input"
                          type="text"
                          placeholder="输入 0,2,4 表示周一/三/五（0=周一，6=周日）"
                        />
                      </label>
                    </div>
                    <p v-if="detailForm.recurrence_rule === 'weekdays'" class="settings-inline-note">{{ weekdayRecurrenceHint }}</p>
                  </template>
                </div>
              </div>
            </div>
          </div>
        </section>

        <section class="detail-section-card">
          <button type="button" class="detail-section-toggle" @click="toggleDetailSection('tags')">
            <span>标签</span>
            <strong>{{ isDetailSectionExpanded('tags') ? '收起' : '展开' }}</strong>
          </button>
          <div v-if="isDetailSectionExpanded('tags')" class="detail-section-body">
            <div class="detail-block">
              <div class="tag-editor detail-tag-editor">
                <div v-if="detailForm.tags.length" class="tag-chip-list">
                  <button
                    v-for="tag in detailForm.tags"
                    :key="`detail-${tag}`"
                    type="button"
                    class="tag-chip editable"
                    :style="getTagStyle(tag)"
                    @click="removeTag(detailForm.tags, tag)"
                  >
                    <span>#{{ tag }}</span>
                    <strong>×</strong>
                  </button>
                </div>
                <div class="tag-input-wrap">
                  <input
                    v-model="detailTagInput"
                    class="tag-input"
                    type="text"
                    placeholder="输入标签后回车"
                    @keydown.enter.prevent="commitDetailTag"
                  />
                  <div v-if="getTagSuggestions(detailTagInput, detailForm.tags).length" class="tag-suggestion-menu">
                    <button
                      v-for="tag in getTagSuggestions(detailTagInput, detailForm.tags)"
                      :key="`detail-suggest-${tag.name}`"
                      type="button"
                      class="tag-suggestion-item"
                      :style="getTagStyle(tag.name)"
                      @click="addTag(detailForm.tags, tag.name); detailTagInput = ''"
                    >
                      #{{ tag.name }}
                    </button>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </section>
      </template>

      <div v-else class="detail-empty">
        <h2>选择一个任务</h2>
        <p>点击列表中的任务后，再在这里查看和编辑详情。</p>
      </div>
    </aside>

    <div v-if="mobileSidebarOpen" class="mobile-sidebar-scrim" @click="closeMobileSidebar"></div>

    <nav class="mobile-bottom-nav" aria-label="移动端快捷入口">
      <button
        v-if="inboxList"
        type="button"
        class="mobile-bottom-item"
        :class="{ active: String(inboxList.id) === String(selectedListId) && !selectedTag && !showCompleted }"
        @click="handleSelectList(String(inboxList.id))"
      >
        <AppIcon name="inbox" :size="18" />
      </button>
      <button
        type="button"
        class="mobile-bottom-item"
        :class="{ active: !selectedGroupId && !selectedListId && !selectedTag && !showCompleted && currentView === 'list' }"
        @click="handleSelectGlobalList"
      >
        <AppIcon name="all" :size="18" />
      </button>
      <button
        type="button"
        class="mobile-bottom-item"
        :class="{ active: showCompleted && currentView === 'list' }"
        @click="handleSelectCompleted"
      >
        <AppIcon name="completed" :size="18" />
      </button>
      <button
        type="button"
        class="mobile-bottom-item"
        @click="handleOpenSettings"
      >
        <AppIcon name="settings" :size="18" />
      </button>
    </nav>

    <div v-if="metadataSearchOpen" class="modal-mask" @click.self="metadataSearchOpen = false">
      <div class="modal-panel task-filter-modal">
        <div class="modal-head">
          <h2>条件筛选</h2>
          <button type="button" class="ghost-button compact" @click="metadataSearchOpen = false">关闭</button>
        </div>
        <div class="modal-grid task-filter-grid">
          <label class="field-block">
            <span>清单</span>
            <select v-model="searchFilters.listId">
              <option value="">全部清单</option>
              <option v-for="list in lists" :key="`filter-list-${list.id}`" :value="String(list.id)">
                {{ getDisplayListName(list) }}
              </option>
            </select>
          </label>
          <label class="field-block">
            <span>标签</span>
            <select v-model="searchFilters.tag">
              <option value="">全部标签</option>
              <option v-for="tag in allTags" :key="`filter-tag-${tag.name}`" :value="tag.name">
                #{{ tag.name }}
              </option>
            </select>
          </label>
          <label class="field-block">
            <span>优先级</span>
            <select v-model="searchFilters.priority">
              <option value="">全部优先级</option>
              <option v-for="option in priorityOptions" :key="`filter-priority-${option.value}`" :value="option.value">
                {{ option.label }}
              </option>
            </select>
          </label>
          <label class="field-block">
            <span>状态</span>
            <select v-model="searchFilters.status">
              <option value="">全部状态</option>
              <option v-for="(meta, key) in taskStatusMeta" :key="`filter-status-${key}`" :value="key">
                {{ meta.label }}
              </option>
            </select>
          </label>
          <label class="field-block">
            <span>时间从</span>
            <input v-model="searchFilters.dateFrom" type="date" />
          </label>
          <label class="field-block">
            <span>时间到</span>
            <input v-model="searchFilters.dateTo" type="date" />
          </label>
        </div>
        <div class="modal-actions">
          <button type="button" class="ghost-button" @click="resetSearchFilters">清空</button>
          <button type="button" class="primary-button" @click="metadataSearchOpen = false">应用</button>
        </div>
      </div>
    </div>

    <div v-if="advancedModalOpen" class="modal-mask" @click.self="closeAdvancedModal">
      <div class="modal-panel">
        <div class="modal-head">
          <h2>完整创建任务</h2>
          <button type="button" class="ghost-button compact" @click="closeAdvancedModal">关闭</button>
        </div>

        <div class="modal-grid">
          <label class="field-block full">
            <span>标题</span>
            <input v-model="advancedForm.title" type="text" placeholder="例如：整理项目周报" />
          </label>
          <label class="field-block full">
            <span>描述</span>
            <textarea v-model="advancedForm.description" rows="3" placeholder="描述任务背景和说明"></textarea>
          </label>
          <label class="field-block full">
            <span>标签</span>
            <input v-model="advancedForm.tags_text" type="text" placeholder="多个标签用逗号分隔" />
          </label>
          <label class="field-block full">
            <span>周目标</span>
            <select v-model="advancedForm.weekly_goal_id">
              <option value="">暂不关联</option>
              <option v-for="goal in weeklyGoals" :key="`advanced-goal-${goal.id}`" :value="String(goal.id)">
                {{ goal.title }}
              </option>
            </select>
          </label>

          <div class="field-block full">
            <span>优先级</span>
            <div class="priority-grid">
              <button
                v-for="option in priorityOptions"
                :key="option.value"
                type="button"
                class="icon-choice"
                :class="{ active: advancedForm.priority === option.value }"
                @click="setAdvancedPriority(option.value)"
              >
                <span class="icon-mark">{{ option.icon }}</span>
                <span>{{ option.label }}</span>
              </button>
            </div>
          </div>

          <div class="field-block">
            <span>开始时间</span>
            <input v-model="advancedForm.start_at" type="datetime-local" />
          </div>
          <div class="field-block">
            <span>截止时间</span>
            <input v-model="advancedForm.due_date" type="datetime-local" />
          </div>
          <div class="field-block">
            <span>预计时长</span>
            <input v-model="advancedForm.estimated_duration_minutes" type="number" min="1" step="5" placeholder="分钟" />
          </div>
          <div class="field-block full">
            <label class="inline-check">
              <input v-model="advancedForm.auto_complete_on_overdue" type="checkbox" />
              <span>任务过期后自动标记为已完成</span>
            </label>
          </div>

          <div class="field-block full">
            <span>提醒</span>
            <div class="pill-group">
              <button
                v-for="preset in reminderPresets"
                :key="preset.minutes"
                type="button"
                class="pill-button"
                :class="{ active: advancedForm.notify_enabled && Number(advancedForm.notify_offset_minutes) === preset.minutes }"
                @click="applyReminderPreset(advancedForm, preset.minutes)"
              >
                {{ preset.label }}
              </button>
              <button type="button" class="pill-button" @click="clearReminder(advancedForm)">关闭提醒</button>
            </div>
          </div>

          <div v-if="advancedForm.notify_enabled" class="field-block full">
            <span>通知方式</span>
            <div v-if="enabledNotifyProviders.length" class="notify-channel-row">
              <button
                v-for="provider in enabledNotifyProviders"
                :key="`advanced-notify-${provider.value}`"
                type="button"
                class="notify-channel-chip"
                :class="{ active: hasNotifyChannel(advancedForm, provider.value) }"
                @click="toggleNotifyChannel(advancedForm, provider.value)"
              >
                <span>{{ provider.icon }}</span>
                <span>{{ provider.label }}</span>
              </button>
            </div>
            <p v-else class="notify-channel-empty">请先到设置页启用至少一个通知组件。</p>
          </div>

          <div class="field-block">
            <span>提醒时间</span>
            <input v-model="advancedForm.reminder_at" type="datetime-local" />
          </div>
          <div class="field-block">
            <span>提前分钟</span>
            <input v-model="advancedForm.notify_offset_minutes" type="number" min="0" />
          </div>

          <div class="field-block full">
            <span>重复</span>
            <div class="pill-group">
              <button
                v-for="option in recurrenceOptions"
                :key="option.value || 'none'"
                type="button"
                class="pill-button"
                :class="{ active: advancedForm.recurrence_rule === option.value }"
                @click="advancedForm.recurrence_rule = option.value"
              >
                <span>{{ option.icon }}</span>
                <span>{{ option.label }}</span>
              </button>
            </div>
          </div>

          <div class="field-block">
            <span>重复间隔</span>
            <input v-model="advancedForm.recurrence_interval" type="number" min="1" />
          </div>
          <div class="field-block">
            <span>结束时间</span>
            <input v-model="advancedForm.recurrence_end_at" type="datetime-local" />
          </div>
          <div class="field-block full">
            <span>每周重复日</span>
            <input v-model="advancedForm.recurrence_days_text" type="text" placeholder="仅每周重复时使用，输入 0,2,4 表示周一/三/五（0=周一，6=周日）" />
            <p v-if="advancedForm.recurrence_rule === 'weekdays'" class="settings-inline-note">{{ weekdayRecurrenceHint }}</p>
          </div>
        </div>

        <div class="modal-actions">
          <button type="button" class="ghost-button" @click="closeAdvancedModal">取消</button>
          <button type="button" class="primary-button" :disabled="!advancedForm.title" @click="submitAdvancedTask">创建</button>
        </div>
      </div>
    </div>

    <div v-if="listCreateModalOpen" class="modal-mask" @click.self="closeCreateListModal">
      <div class="modal-panel modal-panel-compact">
        <div class="modal-head">
          <h2>新建清单</h2>
          <button type="button" class="ghost-button compact" @click="closeCreateListModal">关闭</button>
        </div>
        <div class="modal-grid single-column-grid">
          <label class="field-block full">
            <span>清单名称</span>
            <input
              v-model="listCreateName"
              type="text"
              placeholder="例如：工作、学习、生活"
              @keydown.enter.prevent="submitCreateList"
            />
          </label>
        </div>
        <div class="modal-actions">
          <button type="button" class="ghost-button" @click="closeCreateListModal">取消</button>
          <button type="button" class="primary-button" :disabled="!listCreateName.trim()" @click="submitCreateList">创建</button>
        </div>
      </div>
    </div>

    <div v-if="listMoveModalOpen" class="modal-mask" @click.self="closeMoveListModal">
      <div class="modal-panel modal-panel-compact">
        <div class="modal-head">
          <h2>移动到分组</h2>
          <button type="button" class="ghost-button compact" @click="closeMoveListModal">关闭</button>
        </div>
        <div class="modal-grid single-column-grid">
          <label class="field-block full">
            <span>目标分组</span>
            <select v-model="listMoveTargetId">
              <option value="" disabled>请选择分组</option>
              <option v-for="group in listGroups" :key="group.id" :value="String(group.id)">
                {{ group.name }}
              </option>
            </select>
          </label>
        </div>
        <div class="modal-actions">
          <button type="button" class="ghost-button" @click="closeMoveListModal">取消</button>
          <button type="button" class="primary-button" :disabled="!listMoveTargetId" @click="submitMoveListToGroup">确认移动</button>
        </div>
      </div>
    </div>

    <div v-if="calendarTaskModalOpen" class="modal-mask" @click.self="closeCalendarTaskModal">
      <div class="modal-panel modal-panel-compact">
        <div class="modal-head">
          <h2>日历创建任务</h2>
          <button type="button" class="ghost-button compact" @click="closeCalendarTaskModal">关闭</button>
        </div>
        <div class="modal-grid single-column-grid">
          <label class="field-block full">
            <span>标题</span>
            <input v-model="calendarTaskForm.title" type="text" placeholder="例如：项目评审" @keydown.enter.prevent="submitCalendarTask" />
          </label>
          <label class="field-block full">
            <span>开始时间</span>
            <input v-model="calendarTaskForm.start_at" type="datetime-local" />
          </label>
          <label class="field-block full">
            <span>结束时间</span>
            <input v-model="calendarTaskForm.due_date" type="datetime-local" />
          </label>
        </div>
        <div class="modal-actions">
          <button type="button" class="ghost-button" @click="closeCalendarTaskModal">取消</button>
          <button type="button" class="primary-button" :disabled="!calendarTaskForm.title.trim()" @click="submitCalendarTask">创建</button>
        </div>
      </div>
    </div>

    <div v-if="renameModalOpen" class="modal-mask" @click.self="closeRenameModal">
      <div class="modal-panel modal-panel-compact">
        <div class="modal-head">
          <h2>{{ renameModalTitle }}</h2>
          <button type="button" class="ghost-button compact" @click="closeRenameModal">关闭</button>
        </div>
        <div class="modal-grid single-column-grid">
          <label class="field-block full">
            <span>名称</span>
            <input
              v-model="renameModalValue"
              type="text"
              placeholder="请输入名称"
              @keydown.enter.prevent="submitRename"
            />
          </label>
        </div>
        <div class="modal-actions">
          <button type="button" class="ghost-button" @click="closeRenameModal">取消</button>
          <button type="button" class="primary-button" :disabled="!renameModalValue.trim()" @click="submitRename">保存</button>
        </div>
      </div>
    </div>

    <div v-if="confirmModalOpen" class="modal-mask" @click.self="closeConfirmDialog">
      <div class="modal-panel modal-panel-compact">
        <div class="modal-head">
          <h2>{{ confirmModalTitle }}</h2>
          <button type="button" class="ghost-button compact" @click="closeConfirmDialog">关闭</button>
        </div>
        <div class="modal-grid single-column-grid">
          <p class="settings-inline-note">{{ confirmModalMessage }}</p>
        </div>
        <div class="modal-actions">
          <button type="button" class="ghost-button" @click="closeConfirmDialog">取消</button>
          <button type="button" class="primary-button" @click="submitConfirmDialog">确认</button>
        </div>
      </div>
    </div>

    <div v-if="noticeModalOpen" class="modal-mask" @click.self="closeNoticeModal">
      <div class="modal-panel modal-panel-compact">
        <div class="modal-head">
          <h2>{{ noticeModalTitle }}</h2>
          <button type="button" class="ghost-button compact" @click="closeNoticeModal">关闭</button>
        </div>
        <div class="modal-grid single-column-grid">
          <p class="settings-inline-note">{{ noticeModalMessage }}</p>
        </div>
        <div class="modal-actions">
          <button type="button" class="primary-button" @click="closeNoticeModal">我知道了</button>
        </div>
      </div>
    </div>

    <div v-if="postponeModalOpen" class="modal-mask" @click.self="closePostponeModal">
      <div class="modal-panel modal-panel-compact">
        <div class="modal-head">
          <h2>延期任务</h2>
          <button type="button" class="ghost-button compact" @click="closePostponeModal">关闭</button>
        </div>
        <div class="modal-grid single-column-grid">
          <label class="field-block full">
            <span>新的截止时间</span>
            <input v-model="postponeDueDate" type="datetime-local" step="60" />
          </label>
        </div>
        <div class="modal-actions">
          <button type="button" class="ghost-button" @click="closePostponeModal">取消</button>
          <button type="button" class="primary-button" :disabled="!postponeDueDate" @click="submitPostponeTask">确认延期</button>
        </div>
      </div>
    </div>

    <div v-if="reopenModalOpen" class="modal-mask" @click.self="closeReopenModal">
      <div class="modal-panel modal-panel-compact">
        <div class="modal-head">
          <h2>重开任务</h2>
          <button type="button" class="ghost-button compact" @click="closeReopenModal">关闭</button>
        </div>
        <div class="modal-grid single-column-grid">
          <p class="settings-inline-note">该任务开启了过期自动清理，请先设置新的截止时间再重开，避免被立即再次清理。</p>
          <label class="field-block full">
            <span>新的截止时间</span>
            <input v-model="reopenDueDate" type="datetime-local" step="60" :min="getNowDateTimeLocal()" />
          </label>
        </div>
        <div class="modal-actions">
          <button type="button" class="ghost-button" @click="closeReopenModal">取消</button>
          <button type="button" class="primary-button" :disabled="!reopenDueDate" @click="submitReopenTask">确认重开</button>
        </div>
      </div>
    </div>

    <div v-if="moveModalOpen" class="modal-mask" @click.self="closeMoveModal">
      <div class="modal-panel modal-panel-compact">
        <div class="modal-head">
          <h2>移动任务</h2>
          <button type="button" class="ghost-button compact" @click="closeMoveModal">关闭</button>
        </div>
        <div class="modal-grid single-column-grid">
          <label class="field-block full">
            <span>目标清单</span>
            <select v-model="moveTargetListId">
              <option value="" disabled>请选择清单</option>
              <option v-for="list in moveTaskOptions" :key="list.id" :value="String(list.id)">
                {{ getDisplayListName(list) }}
              </option>
            </select>
          </label>
        </div>
        <div class="modal-actions">
          <button type="button" class="ghost-button" @click="closeMoveModal">取消</button>
          <button type="button" class="primary-button" :disabled="!moveTargetListId" @click="submitMoveTask">确认移动</button>
        </div>
      </div>
    </div>
  </main>
</template>
