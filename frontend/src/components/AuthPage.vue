<script setup>
defineProps({
  authMode: {
    type: String,
    required: true,
  },
  loginForm: {
    type: Object,
    required: true,
  },
  registerForm: {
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

const emit = defineEmits(['switch-mode', 'login', 'register'])
</script>

<template>
  <div class="auth-page">
    <header class="auth-topbar">
      <div class="brand">
        <span class="brand-mark">✓</span>
        <span class="brand-text">TimeAssistant</span>
      </div>

      <div class="auth-topbar-action">
        <span>{{ authMode === 'login' ? '还没有账号？' : '已有账号？' }}</span>
        <button class="topbar-button" @click="emit('switch-mode', authMode === 'login' ? 'register' : 'login')">
          {{ authMode === 'login' ? '注册' : '登录' }}
        </button>
      </div>
    </header>

    <section class="auth-stage">
      <div class="auth-card-minimal">
        <div class="auth-card-head">
          <h1>{{ authMode === 'login' ? '登录' : '注册' }}</h1>
          <p>{{ authMode === 'login' ? '继续管理你的任务与清单' : '创建账号并开始使用' }}</p>
        </div>

        <form v-if="authMode === 'login'" class="stack" @submit.prevent="emit('login')">
          <input v-model="loginForm.email" type="email" placeholder="邮箱" />
          <input v-model="loginForm.password" type="password" placeholder="密码" />
          <button class="primary-button auth-submit" :disabled="loading">登录</button>
        </form>

        <form v-else class="stack" @submit.prevent="emit('register')">
          <input v-model="registerForm.username" type="text" placeholder="用户名" />
          <input v-model="registerForm.email" type="email" placeholder="邮箱" />
          <input v-model="registerForm.password" type="password" placeholder="至少 8 位密码" />
          <button class="primary-button auth-submit" :disabled="loading">注册</button>
        </form>

        <p v-if="message" class="feedback success">{{ message }}</p>
        <p v-if="error" class="feedback error">{{ error }}</p>
      </div>
    </section>
  </div>
</template>
