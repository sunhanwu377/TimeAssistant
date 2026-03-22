<script setup>
defineProps({
  user: {
    type: Object,
    default: null,
  },
})

const emit = defineEmits(['back', 'logout'])
</script>

<template>
  <main class="settings-shell">
    <aside class="settings-side">
      <div class="settings-brand">
        <span class="brand-mark small">✓</span>
        <span>TimeAssistant</span>
      </div>
      <button class="ghost-button wide" @click="emit('back')">返回任务</button>
      <button class="ghost-button wide" @click="emit('logout')">退出登录</button>
    </aside>

    <section class="settings-main">
      <div class="settings-header">
        <h1>配置</h1>
        <p>将登录信息和当前应用状态分离管理。</p>
      </div>

      <div class="settings-grid">
        <article class="settings-card">
          <h2>账户信息</h2>
          <dl class="settings-meta">
            <div>
              <dt>用户名</dt>
              <dd>{{ user?.username || '-' }}</dd>
            </div>
            <div>
              <dt>邮箱</dt>
              <dd>{{ user?.email || '-' }}</dd>
            </div>
          </dl>
        </article>

        <article class="settings-card">
          <h2>前端结构</h2>
          <ul class="settings-list">
            <li>登录/注册页独立组件</li>
            <li>任务管理页独立组件</li>
            <li>配置页独立组件</li>
          </ul>
        </article>

        <article class="settings-card">
          <h2>说明</h2>
          <p>当前配置页先承载账户展示和页面入口，后续可以继续扩展通知、LLM、Webhook 等设置。</p>
        </article>
      </div>
    </section>
  </main>
</template>
