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

const navItems = [
  { page: 'tasks', label: '任务', icon: 'all', event: 'navigate-home' },
  { page: 'today', label: '今日', icon: 'completed', event: 'open-today' },
  { page: 'planning', label: '规划', icon: 'quadrant', event: 'open-planning' },
  { page: 'settings', label: '设置', icon: 'settings', event: 'open-settings' },
]

function handleNav(eventName) {
  emit(eventName)
}
</script>

<template>
  <aside :class="['app-rail', railClass]">
    <div class="rail-top">
      <div class="rail-avatar" title="TimeAssistant">
        <BrandLogo :size="24" />
      </div>
      <button
        v-for="item in navItems"
        :key="item.page"
        type="button"
        class="rail-icon"
        :class="{ active: currentPage === item.page }"
        :aria-label="item.label"
        @click="handleNav(item.event)"
      >
        <AppIcon :name="item.icon" :size="20" :stroke-width="1.8" />
        <span class="rail-label">{{ item.label }}</span>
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
