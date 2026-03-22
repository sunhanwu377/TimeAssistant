<script setup>
import { computed } from 'vue'

const props = defineProps({
  user: {
    type: Object,
    default: null,
  },
  lists: {
    type: Array,
    required: true,
  },
  tasks: {
    type: Array,
    required: true,
  },
  selectedListId: {
    type: String,
    default: '',
  },
  selectedTaskId: {
    type: [String, Number, null],
    default: null,
  },
  taskForm: {
    type: Object,
    required: true,
  },
  naturalLanguageForm: {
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
  'select-list',
  'select-task',
  'create-list',
  'create-task',
  'create-natural-language-task',
  'toggle-task',
  'open-settings',
  'logout',
])

const selectedList = computed(() => {
  return props.lists.find((item) => String(item.id) === String(props.selectedListId)) || null
})

const pendingTasks = computed(() => props.tasks.filter((item) => item.status !== 'completed'))
const completedTasks = computed(() => props.tasks.filter((item) => item.status === 'completed'))
const selectedTask = computed(() => {
  return props.tasks.find((item) => String(item.id) === String(props.selectedTaskId)) || pendingTasks.value[0] || completedTasks.value[0] || null
})
</script>

<template>
  <main class="task-shell">
    <aside class="task-rail">
      <div class="rail-top">
        <div class="rail-avatar">{{ user?.username?.slice(0, 1) || 'T' }}</div>
        <button class="rail-icon active">✓</button>
        <button class="rail-icon" @click="emit('open-settings')">⚙</button>
      </div>

      <div class="rail-bottom">
        <button class="rail-icon subtle" @click="emit('logout')">⎋</button>
      </div>
    </aside>

    <aside class="task-sidebar">
      <div class="sidebar-head">
        <h2>清单</h2>
        <button class="ghost-button compact" :disabled="loading" @click="emit('create-list')">新建</button>
      </div>

      <div class="sidebar-section">
        <button
          class="smart-item"
          :class="{ active: !selectedListId }"
          @click="emit('select-list', '')"
        >
          <span>所有任务</span>
          <strong>{{ tasks.length }}</strong>
        </button>
      </div>

      <div class="sidebar-section">
        <p class="section-label">我的清单</p>
        <button
          v-for="list in lists"
          :key="list.id"
          class="list-item"
          :class="{ active: String(list.id) === String(selectedListId) }"
          @click="emit('select-list', String(list.id))"
        >
          <span>{{ list.name }}</span>
          <strong>{{ list.pending_task_count }}</strong>
        </button>
      </div>
    </aside>

    <section class="task-board">
      <header class="board-header">
        <div>
          <p class="board-caption">任务</p>
          <h1>{{ selectedList?.name || '所有' }}</h1>
        </div>
        <button class="ghost-button compact" @click="emit('open-settings')">配置</button>
      </header>

      <div class="quick-entry">
        <form class="quick-form" @submit.prevent="emit('create-task')">
          <input v-model="taskForm.title" type="text" placeholder="添加任务，例如：整理本周计划" />
          <select v-model="taskForm.priority" class="quick-priority">
            <option value="low">low</option>
            <option value="medium">medium</option>
            <option value="high">high</option>
            <option value="q1">q1</option>
            <option value="q2">q2</option>
            <option value="q3">q3</option>
            <option value="q4">q4</option>
          </select>
          <button class="primary-button compact-button" :disabled="loading || !taskForm.title">添加</button>
        </form>
      </div>

      <div class="quick-entry soft">
        <form class="quick-form natural" @submit.prevent="emit('create-natural-language-task')">
          <input
            v-model="naturalLanguageForm.text"
            type="text"
            placeholder="直接输入：下周一上午九点每周例会"
          />
          <button class="ghost-button compact" :disabled="loading || !naturalLanguageForm.text">自然语言创建</button>
        </form>
      </div>

      <p v-if="message" class="feedback success slim">{{ message }}</p>
      <p v-if="error" class="feedback error slim">{{ error }}</p>

      <div class="task-group">
        <div class="group-head">
          <h3>待办</h3>
          <span>{{ pendingTasks.length }}</span>
        </div>
        <div v-if="pendingTasks.length" class="tick-list">
          <article
            v-for="task in pendingTasks"
            :key="task.id"
            class="tick-row"
            :class="{ selected: String(task.id) === String(selectedTask?.id || '') }"
            @click="emit('select-task', task.id)"
          >
            <button class="check-circle" @click.stop="emit('toggle-task', task)"></button>
            <div class="tick-main">
              <strong>{{ task.title }}</strong>
              <p>{{ task.description || '未填写描述' }}</p>
            </div>
            <div class="tick-meta">
              <span>{{ task.priority }}</span>
              <span v-if="task.recurrence_rule">{{ task.recurrence_rule }}</span>
            </div>
          </article>
        </div>
        <p v-else class="empty-text">当前没有待办任务。</p>
      </div>

      <div class="task-group">
        <div class="group-head">
          <h3>已完成</h3>
          <span>{{ completedTasks.length }}</span>
        </div>
        <div v-if="completedTasks.length" class="tick-list compact-list">
          <article
            v-for="task in completedTasks"
            :key="task.id"
            class="tick-row done"
            :class="{ selected: String(task.id) === String(selectedTask?.id || '') }"
            @click="emit('select-task', task.id)"
          >
            <button class="check-circle checked" @click.stop="emit('toggle-task', task)">✓</button>
            <div class="tick-main">
              <strong>{{ task.title }}</strong>
              <p>{{ task.completed_at || '已完成' }}</p>
            </div>
          </article>
        </div>
      </div>
    </section>

    <aside class="task-detail">
      <template v-if="selectedTask">
        <div class="detail-head">
          <div class="detail-title-row">
            <button
              class="check-circle"
              :class="{ checked: selectedTask.status === 'completed' }"
              @click="emit('toggle-task', selectedTask)"
            >
              {{ selectedTask.status === 'completed' ? '✓' : '' }}
            </button>
            <h2>{{ selectedTask.title }}</h2>
          </div>
        </div>

        <div class="detail-block">
          <span class="detail-label">描述</span>
          <p>{{ selectedTask.description || '暂无描述' }}</p>
        </div>

        <div class="detail-grid">
          <div class="detail-chip">
            <span>优先级</span>
            <strong>{{ selectedTask.priority }}</strong>
          </div>
          <div class="detail-chip">
            <span>状态</span>
            <strong>{{ selectedTask.status }}</strong>
          </div>
          <div class="detail-chip">
            <span>开始时间</span>
            <strong>{{ selectedTask.start_at || '-' }}</strong>
          </div>
          <div class="detail-chip">
            <span>截止时间</span>
            <strong>{{ selectedTask.due_date || '-' }}</strong>
          </div>
        </div>

        <div class="detail-block">
          <span class="detail-label">标签</span>
          <div class="detail-tags">
            <span v-for="tag in selectedTask.tags" :key="tag">{{ tag }}</span>
            <span v-if="!selectedTask.tags.length">无标签</span>
          </div>
        </div>

        <div class="detail-block">
          <span class="detail-label">重复规则</span>
          <p>{{ selectedTask.recurrence_rule || '无' }}</p>
        </div>
      </template>

      <div v-else class="detail-empty">
        <h2>选择一个任务</h2>
        <p>右侧会展示任务详情和当前状态。</p>
      </div>
    </aside>
  </main>
</template>
