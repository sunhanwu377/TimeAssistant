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
        type="button"
        class="app-mobile-action"
        :class="{ active: currentPage === 'tasks' }"
        aria-label="任务"
        @click="emit('navigate-home')"
      >
        <AppIcon name="home-color" :size="18" :stroke-width="1.7" />
      </button>
      <button
        type="button"
        class="app-mobile-action"
        :class="{ active: currentPage === 'today' }"
        aria-label="Today"
        @click="emit('open-today')"
      >
        <AppIcon name="today-color" :size="18" :stroke-width="1.6" />
      </button>
      <button
        type="button"
        class="app-mobile-action"
        :class="{ active: currentPage === 'planning' }"
        aria-label="智能分析"
        @click="emit('open-planning')"
      >
        <AppIcon name="planning-color" :size="18" :stroke-width="1.55" />
      </button>
      <button
        type="button"
        class="app-mobile-action"
        :class="{ active: currentPage === 'settings' }"
        aria-label="设置"
        @click="emit('open-settings')"
      >
        <AppIcon name="settings-color" :size="18" :stroke-width="1.55" />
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
