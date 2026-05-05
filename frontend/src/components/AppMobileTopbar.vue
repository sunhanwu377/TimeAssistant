<script setup>
import AppIcon from './AppIcon.vue'

const props = defineProps({
  currentPage: {
    type: String,
    default: 'tasks',
  },
  title: {
    type: String,
    default: '',
  },
  subtitle: {
    type: String,
    default: '',
  },
  leadingLabel: {
    type: String,
    default: '',
  },
  leadingIcon: {
    type: String,
    default: 'all',
  },
})

const emit = defineEmits(['leading-click', 'navigate-home', 'open-today', 'open-planning', 'open-settings', 'logout'])

const navItems = [
  { page: 'tasks', label: '任务', icon: 'all', event: 'navigate-home' },
  { page: 'today', label: '今日', icon: 'completed', event: 'open-today' },
  { page: 'planning', label: '规划', icon: 'quadrant', event: 'open-planning' },
  { page: 'settings', label: '设置', icon: 'settings', event: 'open-settings' },
]
</script>

<template>
  <header class="app-mobile-topbar">
    <button
      type="button"
      class="app-mobile-leading"
      @click="emit('leading-click')"
    >
      <AppIcon :name="leadingIcon" :size="16" :stroke-width="1.8" />
      <span>{{ leadingLabel }}</span>
    </button>

    <div class="app-mobile-title">
      <strong>{{ title }}</strong>
      <small v-if="subtitle">{{ subtitle }}</small>
    </div>

    <div class="app-mobile-actions">
      <button
        v-for="item in navItems"
        :key="item.page"
        type="button"
        class="app-mobile-action"
        :class="{ active: currentPage === item.page }"
        :aria-label="item.label"
        @click="emit(item.event)"
      >
        <AppIcon :name="item.icon" :size="17" :stroke-width="1.8" />
        <span>{{ item.label }}</span>
      </button>
      <button
        type="button"
        class="app-mobile-action subtle"
        aria-label="退出登录"
        @click="emit('logout')"
      >
        <AppIcon name="logout" :size="16" />
      </button>
    </div>
  </header>
</template>
