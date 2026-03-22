<script setup>
defineProps({
  label: {
    type: String,
    default: '',
  },
  size: {
    type: Number,
    default: 30,
  },
})
</script>

<template>
  <span class="brand-logo" :class="{ 'brand-logo--with-text': label }">
    <span class="brand-logo-mark" :style="{ width: `${size}px`, height: `${size}px` }" aria-hidden="true">
      <svg class="brand-logo-svg" viewBox="0 0 64 64" xmlns="http://www.w3.org/2000/svg" role="img">
        <defs>
          <linearGradient id="timeassistantLogoGradient" x1="12" y1="10" x2="52" y2="54" gradientUnits="userSpaceOnUse">
            <stop offset="0" stop-color="#6f82ff" />
            <stop offset="0.55" stop-color="#4b6bfb" />
            <stop offset="1" stop-color="#2f4fd8" />
          </linearGradient>
          <linearGradient id="timeassistantAccentGradient" x1="18" y1="16" x2="46" y2="46" gradientUnits="userSpaceOnUse">
            <stop offset="0" stop-color="#ffd67a" />
            <stop offset="1" stop-color="#ff9f43" />
          </linearGradient>
        </defs>
        <rect x="6" y="6" width="52" height="52" rx="16" fill="url(#timeassistantLogoGradient)" />
        <circle cx="32" cy="32" r="15" fill="rgba(255,255,255,0.16)" />
        <circle cx="32" cy="32" r="13" fill="none" stroke="rgba(255,255,255,0.84)" stroke-width="2.5" />
        <path d="M32 22V32L39.5 36.5" fill="none" stroke="#ffffff" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round" />
        <path d="M23 41.5L28.5 47L41.5 33.5" fill="none" stroke="url(#timeassistantAccentGradient)" stroke-width="4.4" stroke-linecap="round" stroke-linejoin="round" />
      </svg>
    </span>
    <span v-if="label" class="brand-logo-text">{{ label }}</span>
  </span>
</template>
