<script setup>
import BrandLogo from './BrandLogo.vue'

defineProps({
  authMode: {
    type: String,
    required: true,
  },
  loginForm: {
    type: Object,
    required: true,
  },
  forgotForm: {
    type: Object,
    required: true,
  },
  resetForm: {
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

const emit = defineEmits([
  'switch-mode',
  'login',
  'forgot-password',
  'reset-password',
  'register',
])
</script>

<template>
  <div class="auth-page">
    <header class="auth-topbar">
      <div class="brand">
        <BrandLogo label="TimeAssistant" :size="30" />
      </div>
    </header>

    <section class="auth-stage">
      <div class="auth-card-minimal">
        <div class="auth-card-head">
          <h1>
            {{
              authMode === 'login'
                ? '登录'
                : authMode === 'forgot'
                  ? '找回密码'
                  : authMode === 'reset'
                    ? '重置密码'
                    : '注册'
            }}
          </h1>
          <p>
            {{
              authMode === 'login'
                ? '继续管理你的任务与清单'
                : authMode === 'forgot'
                  ? '输入注册邮箱，我们会向你发送密码重置链接'
                  : authMode === 'reset'
                    ? '设置一个新的登录密码'
                    : '创建账号并开始使用'
            }}
          </p>
        </div>

        <form v-if="authMode === 'login'" class="stack" @submit.prevent="emit('login')">
          <input v-model="loginForm.email" type="text" placeholder="请输入用户名或邮箱" />
          <input v-model="loginForm.password" type="password" placeholder="请输入密码" />
          <button class="primary-button auth-submit" :disabled="loading">登录</button>
          <div class="auth-inline-switch auth-inline-actions">
            <button type="button" class="inline-link-button" @click="emit('switch-mode', 'forgot')">忘记密码</button>
            <span class="auth-inline-divider">或</span>
            <span>还没有账号？</span>
            <button type="button" class="inline-link-button" @click="emit('switch-mode', 'register')">立即注册</button>
          </div>
        </form>

        <form v-else-if="authMode === 'forgot'" class="stack" @submit.prevent="emit('forgot-password')">
          <input v-model="forgotForm.email" type="email" placeholder="请输入注册邮箱" />
          <button class="primary-button auth-submit" :disabled="loading">发送重置链接</button>
          <div class="auth-inline-switch">
            <span>想起密码了？</span>
            <button type="button" class="inline-link-button" @click="emit('switch-mode', 'login')">返回登录</button>
          </div>
        </form>

        <form v-else-if="authMode === 'reset'" class="stack" @submit.prevent="emit('reset-password')">
          <input v-model="resetForm.new_password" type="password" placeholder="请输入新密码，至少 8 位" />
          <input v-model="resetForm.confirm_password" type="password" placeholder="请再次输入新密码" />
          <button class="primary-button auth-submit" :disabled="loading">确认重置密码</button>
          <div class="auth-inline-switch">
            <span>不想重置了？</span>
            <button type="button" class="inline-link-button" @click="emit('switch-mode', 'login')">返回登录</button>
          </div>
        </form>

        <form v-else class="stack" @submit.prevent="emit('register')">
          <input v-model="registerForm.username" type="text" placeholder="用户名" />
          <input v-model="registerForm.email" type="email" placeholder="邮箱" />
          <input v-model="registerForm.password" type="password" placeholder="至少 8 位密码" />
          <button class="primary-button auth-submit" :disabled="loading">注册</button>
          <div class="auth-inline-switch">
            <span>已有账号？</span>
            <button type="button" class="inline-link-button" @click="emit('switch-mode', 'login')">返回登录</button>
          </div>
        </form>

        <p v-if="message" class="feedback success">{{ message }}</p>
        <p v-if="error" class="feedback error">{{ error }}</p>
      </div>
    </section>
  </div>
</template>
