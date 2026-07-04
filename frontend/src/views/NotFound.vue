<template>
  <div class="not-found">
    <h2>404</h2>
    <p>页面不存在</p>
    <router-link to="/">返回首页</router-link>
  </div>
</template>

<style scoped>
.not-found {
  height: 100vh;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 8px;
  background: var(--bg-primary);
  color: var(--text-primary);
}
.not-found h2 { font-size: 64px; margin: 0; color: var(--primary-color); }
.not-found a {
  margin-top: 16px;
  color: var(--primary-color);
  text-decoration: none;
}
</style>