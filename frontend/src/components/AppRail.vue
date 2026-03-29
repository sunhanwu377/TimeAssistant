<script setup>
import AppIcon from './AppIcon.vue'
import BrandLogo from './BrandLogo.vue'

const props = defineProps({
  currentPage: {
    type: String,
    default: 'tasks',
  },
  railClass: {
    type: String,
    default: '',
  },
})

const emit = defineEmits(['navigate-home', 'open-today', 'open-planning', 'open-settings', 'logout'])
</script>

<template>
  <aside :class="['app-rail', railClass]">
    <div class="rail-top">
      <div class="rail-avatar">
        <BrandLogo :size="24" />
      </div>
      <button
        type="button"
        class="rail-icon rail-icon-home"
        :class="{ active: currentPage === 'tasks' }"
        aria-label="任务"
        @click="emit('navigate-home')"
      >
        <AppIcon name="home-color" :size="24" :stroke-width="1.7" />
        <span class="rail-label">任务</span>
      </button>
      <button
        type="button"
        class="rail-icon rail-icon-today"
        :class="{ active: currentPage === 'today' }"
        aria-label="Today"
        @click="emit('open-today')"
      >
        <AppIcon name="today-color" :size="24" :stroke-width="1.7" />
        <span class="rail-label">Today</span>
      </button>
      <button
        type="button"
        class="rail-icon rail-icon-planning"
        :class="{ active: currentPage === 'planning' }"
        aria-label="智能分析"
        @click="emit('open-planning')"
      >
        <AppIcon name="planning-color" :size="24" :stroke-width="1.6" />
        <span class="rail-label">规划</span>
      </button>
      <button
        type="button"
        class="rail-icon rail-icon-settings-home"
        :class="{ active: currentPage === 'settings' }"
        aria-label="设置"
        @click="emit('open-settings')"
      >
        <AppIcon name="settings-color" :size="24" :stroke-width="1.55" />
        <span class="rail-label">设置</span>
      </button>
      <button
        type="button"
        class="rail-icon rail-icon-logout-top subtle"
        aria-label="退出登录"
        @click="emit('logout')"
      >
        <AppIcon name="logout" :size="16" />
        <span class="rail-label">退出</span>
      </button>
    </div>
  </aside>
</template>
