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
    <template v-if="name === 'home-color'">
      <defs>
        <linearGradient id="home-color-bg" x1="4" y1="4" x2="20" y2="20" gradientUnits="userSpaceOnUse">
          <stop offset="0" stop-color="#7ea2ff" />
          <stop offset="1" stop-color="#4b6bfb" />
        </linearGradient>
        <linearGradient id="home-color-stroke" x1="7" y1="7" x2="17" y2="17" gradientUnits="userSpaceOnUse">
          <stop offset="0" stop-color="#ffe08a" />
          <stop offset="1" stop-color="#ffb648" />
        </linearGradient>
      </defs>
      <rect x="3.5" y="3.5" width="17" height="17" rx="5" fill="url(#home-color-bg)" />
      <path d="M9 13.5H15" :stroke-width="strokeWidth" stroke="#ffffff" stroke-linecap="round" />
      <path d="M10.2 10.4L12 8.6L13.8 10.4" :stroke-width="strokeWidth" stroke="url(#home-color-stroke)" stroke-linecap="round" stroke-linejoin="round" />
      <path d="M12 8.9V15.2" :stroke-width="strokeWidth" stroke="#ffffff" stroke-linecap="round" />
    </template>
    <template v-else-if="name === 'settings-color'">
      <defs>
        <linearGradient id="settings-color-bg" x1="4" y1="4" x2="20" y2="20" gradientUnits="userSpaceOnUse">
          <stop offset="0" stop-color="#f7fbff" />
          <stop offset="1" stop-color="#e8eefc" />
        </linearGradient>
        <linearGradient id="settings-color-stroke" x1="7" y1="7" x2="17" y2="17" gradientUnits="userSpaceOnUse">
          <stop offset="0" stop-color="#7ea2ff" />
          <stop offset="1" stop-color="#4b6bfb" />
        </linearGradient>
      </defs>
      <rect x="3.5" y="3.5" width="17" height="17" rx="5" fill="url(#settings-color-bg)" />
      <path d="M12 8.8A3.2 3.2 0 1 1 12 15.2A3.2 3.2 0 0 1 12 8.8Z" :stroke-width="strokeWidth" stroke="url(#settings-color-stroke)" />
      <path d="M18.6 12A6.7 6.7 0 0 0 18.5 10.9L20.1 9.7L18.4 6.8L16.3 7.4A6.9 6.9 0 0 0 14.7 6.4L14.4 4H9.6L9.3 6.4A6.9 6.9 0 0 0 7.7 7.4L5.6 6.8L3.9 9.7L5.5 10.9A6.7 6.7 0 0 0 5.4 12C5.4 12.4 5.4 12.8 5.5 13.1L3.9 14.3L5.6 17.2L7.7 16.6C8.2 17 8.9 17.4 9.6 17.6L9.9 20H14.1L14.4 17.6C15.1 17.4 15.8 17 16.3 16.6L18.4 17.2L20.1 14.3L18.5 13.1C18.6 12.8 18.6 12.4 18.6 12Z" :stroke-width="strokeWidth" stroke="url(#settings-color-stroke)" stroke-linecap="round" stroke-linejoin="round" />
    </template>
    <template v-else-if="name === 'planning-color'">
      <defs>
        <linearGradient id="planning-color-bg" x1="4" y1="4" x2="20" y2="20" gradientUnits="userSpaceOnUse">
          <stop offset="0" stop-color="#ecfbf4" />
          <stop offset="1" stop-color="#dff6ea" />
        </linearGradient>
        <linearGradient id="planning-color-stroke" x1="7" y1="7" x2="17" y2="17" gradientUnits="userSpaceOnUse">
          <stop offset="0" stop-color="#24a870" />
          <stop offset="1" stop-color="#177f53" />
        </linearGradient>
      </defs>
      <rect x="3.5" y="3.5" width="17" height="17" rx="5" fill="url(#planning-color-bg)" />
      <path d="M8 7.5H16" :stroke-width="strokeWidth" stroke="url(#planning-color-stroke)" stroke-linecap="round" />
      <path d="M8 12H13.5" :stroke-width="strokeWidth" stroke="url(#planning-color-stroke)" stroke-linecap="round" />
      <path d="M8 16.5H11.5" :stroke-width="strokeWidth" stroke="url(#planning-color-stroke)" stroke-linecap="round" />
      <path d="M16.7 11.4L18.4 13.1L15.4 16.1" :stroke-width="strokeWidth" stroke="#2c8b61" stroke-linecap="round" stroke-linejoin="round" />
    </template>
    <template v-else-if="name === 'today-color'">
      <defs>
        <linearGradient id="today-color-bg" x1="4" y1="4" x2="20" y2="20" gradientUnits="userSpaceOnUse">
          <stop offset="0" stop-color="#fff4d6" />
          <stop offset="1" stop-color="#ffe29a" />
        </linearGradient>
        <linearGradient id="today-color-stroke" x1="7" y1="7" x2="17" y2="17" gradientUnits="userSpaceOnUse">
          <stop offset="0" stop-color="#ef8b17" />
          <stop offset="1" stop-color="#cc5f12" />
        </linearGradient>
      </defs>
      <rect x="3.5" y="3.5" width="17" height="17" rx="5" fill="url(#today-color-bg)" />
      <path d="M8 8.5H16" :stroke-width="strokeWidth" stroke="url(#today-color-stroke)" stroke-linecap="round" />
      <path d="M8 12H16" :stroke-width="strokeWidth" stroke="url(#today-color-stroke)" stroke-linecap="round" />
      <path d="M8 15.5H12.5" :stroke-width="strokeWidth" stroke="url(#today-color-stroke)" stroke-linecap="round" />
      <path d="M15.3 15.1L16.7 16.5L18.7 13.9" :stroke-width="strokeWidth" stroke="#b45309" stroke-linecap="round" stroke-linejoin="round" />
    </template>
    <template v-else-if="name === 'goal-color'">
      <defs>
        <linearGradient id="goal-color-bg" x1="4" y1="4" x2="20" y2="20" gradientUnits="userSpaceOnUse">
          <stop offset="0" stop-color="#fff2d7" />
          <stop offset="1" stop-color="#ffd89a" />
        </linearGradient>
        <linearGradient id="goal-color-stroke" x1="7" y1="7" x2="17" y2="17" gradientUnits="userSpaceOnUse">
          <stop offset="0" stop-color="#df6b1b" />
          <stop offset="1" stop-color="#b64512" />
        </linearGradient>
      </defs>
      <rect x="3.5" y="3.5" width="17" height="17" rx="5" fill="url(#goal-color-bg)" />
      <path d="M7.8 16.2L10.6 13.4" :stroke-width="strokeWidth" stroke="#ffffff" stroke-linecap="round" />
      <path d="M10.8 10.1L16.5 7.8L14.2 13.5L12.8 12.1L10 14.9" :stroke-width="strokeWidth" stroke="url(#goal-color-stroke)" stroke-linecap="round" stroke-linejoin="round" />
      <circle cx="9" cy="16" r="1.4" fill="#ffffff" />
    </template>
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
    <template v-else-if="name === 'filter'">
      <path d="M4.5 6.5H19.5" :stroke-width="strokeWidth" stroke="currentColor" stroke-linecap="round" />
      <path d="M7.5 12H16.5" :stroke-width="strokeWidth" stroke="currentColor" stroke-linecap="round" />
      <path d="M10.5 17.5H13.5" :stroke-width="strokeWidth" stroke="currentColor" stroke-linecap="round" />
      <circle cx="8.5" cy="6.5" r="1.5" fill="currentColor" />
      <circle cx="14.5" cy="12" r="1.5" fill="currentColor" />
      <circle cx="11.5" cy="17.5" r="1.5" fill="currentColor" />
    </template>
  </svg>
</template>
