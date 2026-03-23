<script setup>
const props = defineProps({
  name: {
    type: String,
    required: true,
  },
  size: {
    type: [Number, String],
    default: 16,
  },
  strokeWidth: {
    type: [Number, String],
    default: 1.8,
  },
})
</script>

<template>
  <svg
    class="app-icon"
    :width="size"
    :height="size"
    viewBox="0 0 24 24"
    fill="none"
    xmlns="http://www.w3.org/2000/svg"
    aria-hidden="true"
  >
    <template v-if="name === 'check'">
      <path d="M5 12.5L9.2 16.5L19 6.5" :stroke-width="strokeWidth" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" />
    </template>
    <template v-else-if="name === 'settings'">
      <path d="M12 8.75A3.25 3.25 0 1 1 12 15.25A3.25 3.25 0 0 1 12 8.75Z" :stroke-width="strokeWidth" stroke="currentColor" />
      <path d="M19 12A7 7 0 0 0 18.9 10.8L21 9.2L18.8 5.4L16.2 6.2A7.4 7.4 0 0 0 14.2 5L13.8 2H10.2L9.8 5A7.4 7.4 0 0 0 7.8 6.2L5.2 5.4L3 9.2L5.1 10.8A7 7 0 0 0 5 12C5 12.4 5 12.8 5.1 13.2L3 14.8L5.2 18.6L7.8 17.8C8.4 18.3 9.1 18.7 9.8 19L10.2 22H13.8L14.2 19C14.9 18.7 15.6 18.3 16.2 17.8L18.8 18.6L21 14.8L18.9 13.2C19 12.8 19 12.4 19 12Z" :stroke-width="strokeWidth" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" />
    </template>
    <template v-else-if="name === 'logout'">
      <path d="M10 6H7.5A2.5 2.5 0 0 0 5 8.5V15.5A2.5 2.5 0 0 0 7.5 18H10" :stroke-width="strokeWidth" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" />
      <path d="M13 8L18 12L13 16" :stroke-width="strokeWidth" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" />
      <path d="M18 12H9" :stroke-width="strokeWidth" stroke="currentColor" stroke-linecap="round" />
    </template>
    <template v-else-if="name === 'inbox'">
      <path d="M4 8.5H20V16A2 2 0 0 1 18 18H6A2 2 0 0 1 4 16V8.5Z" :stroke-width="strokeWidth" stroke="currentColor" stroke-linejoin="round" />
      <path d="M4 8.5L6.6 5.5H17.4L20 8.5" :stroke-width="strokeWidth" stroke="currentColor" stroke-linejoin="round" />
      <path d="M9 12.5H15" :stroke-width="strokeWidth" stroke="currentColor" stroke-linecap="round" />
    </template>
    <template v-else-if="name === 'all'">
      <rect x="4" y="5" width="16" height="14" rx="2.5" :stroke-width="strokeWidth" stroke="currentColor" />
      <path d="M8 9H16" :stroke-width="strokeWidth" stroke="currentColor" stroke-linecap="round" />
      <path d="M8 13H14" :stroke-width="strokeWidth" stroke="currentColor" stroke-linecap="round" />
    </template>
    <template v-else-if="name === 'quadrant'">
      <rect x="4.5" y="4.5" width="6.5" height="6.5" rx="1.2" :stroke-width="strokeWidth" stroke="currentColor" />
      <rect x="13" y="4.5" width="6.5" height="6.5" rx="1.2" :stroke-width="strokeWidth" stroke="currentColor" />
      <rect x="4.5" y="13" width="6.5" height="6.5" rx="1.2" :stroke-width="strokeWidth" stroke="currentColor" />
      <rect x="13" y="13" width="6.5" height="6.5" rx="1.2" :stroke-width="strokeWidth" stroke="currentColor" />
    </template>
    <template v-else-if="name === 'calendar'">
      <rect x="4" y="6" width="16" height="14" rx="2.5" :stroke-width="strokeWidth" stroke="currentColor" />
      <path d="M8 4V8" :stroke-width="strokeWidth" stroke="currentColor" stroke-linecap="round" />
      <path d="M16 4V8" :stroke-width="strokeWidth" stroke="currentColor" stroke-linecap="round" />
      <path d="M4 10H20" :stroke-width="strokeWidth" stroke="currentColor" />
      <path d="M8 13H8.01" :stroke-width="strokeWidth" stroke="currentColor" stroke-linecap="round" />
      <path d="M12 13H12.01" :stroke-width="strokeWidth" stroke="currentColor" stroke-linecap="round" />
      <path d="M16 13H16.01" :stroke-width="strokeWidth" stroke="currentColor" stroke-linecap="round" />
    </template>
    <template v-else-if="name === 'completed'">
      <rect x="4.5" y="4.5" width="15" height="15" rx="3" :stroke-width="strokeWidth" stroke="currentColor" />
      <path d="M8.5 12.3L11.1 14.9L15.8 9.8" :stroke-width="strokeWidth" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" />
    </template>
    <template v-else-if="name === 'pin'">
      <path d="M9 4.5H15" :stroke-width="strokeWidth" stroke="currentColor" stroke-linecap="round" />
      <path d="M10 4.5V9L7 12V13H17V12L14 9V4.5" :stroke-width="strokeWidth" stroke="currentColor" stroke-linejoin="round" />
      <path d="M12 13V19.5" :stroke-width="strokeWidth" stroke="currentColor" stroke-linecap="round" />
    </template>
    <template v-else-if="name === 'plus'">
      <path d="M12 5V19" :stroke-width="strokeWidth" stroke="currentColor" stroke-linecap="round" />
      <path d="M5 12H19" :stroke-width="strokeWidth" stroke="currentColor" stroke-linecap="round" />
    </template>
  </svg>
</template>
