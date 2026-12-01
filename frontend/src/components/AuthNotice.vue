<template>
  <div class="auth-notice" :class="`auth-notice--${type}`" :role="type === 'error' ? 'alert' : 'status'">
    <span class="auth-notice-icon" aria-hidden="true">{{ type === 'error' ? '!' : '✓' }}</span>
    <span>{{ message }}</span>
  </div>
</template>

<script>
export default {
  name: 'AuthNotice',
  props: {
    message: { type: String, required: true },
    type: { type: String, default: 'error' }
  }
}
</script>

<style scoped>
.auth-notice {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  margin-top: 16px;
  padding: 12px 14px;
  border: 1px solid;
  border-radius: 12px;
  font-size: 13px;
  line-height: 1.5;
  text-align: left;
  box-shadow: 0 4px 14px rgba(31, 41, 55, 0.04);
}

.auth-notice--error {
  color: #9f303b;
  background: #fff5f5;
  border-color: #f5d5d9;
}

.auth-notice--success {
  color: #157254;
  background: #effaf5;
  border-color: #c9eadb;
}

.auth-notice-icon {
  display: inline-flex;
  flex: 0 0 18px;
  align-items: center;
  justify-content: center;
  height: 18px;
  margin-top: 1px;
  border-radius: 50%;
  background: currentColor;
  color: inherit;
  font-size: 12px;
  font-weight: 700;
}

.auth-notice--error .auth-notice-icon {
  background: #e06a72;
  color: #fff;
}

.auth-notice--success .auth-notice-icon {
  background: #35a779;
  color: #fff;
}
</style>
