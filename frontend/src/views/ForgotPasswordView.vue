<template>
  <div class="forgot-container">
    <div class="animated-background">
      <div class="floating-element planet-1"></div>
      <div class="floating-element planet-2"></div>
      <div class="floating-element planet-3"></div>
      <div class="floating-element star-1"></div>
      <div class="floating-element star-2"></div>
      <div class="floating-element star-3"></div>
      <div class="floating-element circle-1"></div>
      <div class="floating-element circle-2"></div>
    </div>

    <div class="forgot-card">
      <div class="forgot-left">
        <div class="character-image">
          <img src="../images/login.png" alt="重置密码" />
        </div>
      </div>

      <div class="forgot-right">
        <h2 class="title">重置密码</h2>
        <p class="subtitle">请输入账号信息并设置新密码</p>

        <form ref="authForm" class="forgot-form auth-form" novalidate @submit.prevent="handleResetPassword" @input="handleFieldInput">
          <div class="form-group">
            <label>用户名</label>
            <input
              v-model.trim="resetForm.username"
              type="text"
              placeholder="请输入用户名"
              required
            />
          </div>

          <div class="form-group">
            <label>邮箱</label>
            <input
              v-model.trim="resetForm.email"
              type="email"
              placeholder="请输入邮箱"
              required
            />
          </div>

          <div class="form-group">
            <label>新密码</label>
            <PasswordInput v-model="resetForm.new_password" placeholder="请输入新密码" autocomplete="new-password" required :minlength="6" />
          </div>

          <div class="form-group">
            <label>确认新密码</label>
            <PasswordInput v-model="confirmPassword" placeholder="请再次输入新密码" autocomplete="new-password" required :minlength="6" />
          </div>

          <button type="submit" class="reset-btn" :disabled="loading">
            {{ loading ? '重置中...' : '确认重置' }}
          </button>

          <AuthNotice v-if="error" :message="error" />
          <AuthNotice v-if="success" :message="success" type="success" />

          <div class="footer-links">
            <span>想起密码了?</span>
            <router-link to="/login" class="login-link">返回登录</router-link>
          </div>
        </form>
      </div>
    </div>
  </div>
</template>

<script>
import api from '../services/api'
import AuthNotice from '../components/AuthNotice.vue'
import PasswordInput from '../components/PasswordInput.vue'
import { validateAuthForm } from '../utils/authValidation'

export default {
  name: 'ForgotPasswordPage',
  components: { AuthNotice, PasswordInput },
  data() {
    return {
      resetForm: {
        username: '',
        email: '',
        new_password: ''
      },
      confirmPassword: '',
      loading: false,
      error: '',
      success: ''
    }
  },
  methods: {
    handleFieldInput(event) {
      this.error = ''
      event.target.removeAttribute('aria-invalid')
    },
    async handleResetPassword() {
      this.error = ''
      this.success = ''
      this.error = validateAuthForm(this.$refs.authForm)
      if (this.error) return

      if (this.resetForm.new_password !== this.confirmPassword) {
        this.error = '两次输入的密码不一致'
        return
      }

      if (this.resetForm.new_password.length < 6) {
        this.error = '密码长度至少 6 位'
        return
      }

      this.loading = true

      try {
        const response = await api.resetPassword(this.resetForm)
        this.success = response.data?.message || '密码重置成功，请重新登录'

        setTimeout(() => {
          this.$router.push('/login')
        }, 1500)
      } catch (err) {
        const errors = err.response?.data

        if (errors?.non_field_errors?.length) {
          this.error = errors.non_field_errors[0]
        } else if (typeof errors?.detail === 'string') {
          this.error = errors.detail
        } else if (Array.isArray(errors) && errors.length) {
          this.error = errors[0]
        } else {
          this.error = '重置失败，请检查用户名、邮箱和新密码'
        }
      } finally {
        this.loading = false
      }
    }
  }
}
</script>

<style scoped>
* {
  margin: 0;
  padding: 0;
  box-sizing: border-box;
}

.forgot-container {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  background: linear-gradient(135deg, #e8e4f3 0%, #d4cce8 50%, #c4b5fd 100%);
  padding: 20px;
  position: relative;
  overflow: hidden;
}

.animated-background {
  position: absolute;
  top: 0;
  left: 0;
  width: 100%;
  height: 100%;
  pointer-events: none;
  z-index: 0;
}

.floating-element {
  position: absolute;
  border-radius: 50%;
  opacity: 0.6;
}

.planet-1 {
  width: 120px;
  height: 120px;
  background: linear-gradient(135deg, #a78bfa 0%, #818cf8 100%);
  top: 10%;
  left: 5%;
  animation: float-1 8s ease-in-out infinite;
  box-shadow: 0 0 40px rgba(139, 92, 246, 0.4);
}

.planet-2 {
  width: 80px;
  height: 80px;
  background: linear-gradient(135deg, #f59e0b 0%, #fbbf24 100%);
  top: 60%;
  right: 8%;
  animation: float-2 10s ease-in-out infinite;
  box-shadow: 0 0 30px rgba(245, 158, 11, 0.4);
}

.planet-3 {
  width: 60px;
  height: 60px;
  background: linear-gradient(135deg, #ec4899 0%, #f472b6 100%);
  bottom: 15%;
  left: 10%;
  animation: float-3 7s ease-in-out infinite;
  box-shadow: 0 0 25px rgba(236, 72, 153, 0.4);
}

.star-1, .star-2, .star-3 {
  background: #fbbf24;
  clip-path: polygon(50% 0%, 61% 35%, 98% 35%, 68% 57%, 79% 91%, 50% 70%, 21% 91%, 32% 57%, 2% 35%, 39% 35%);
}

.star-1 {
  width: 40px;
  height: 40px;
  top: 20%;
  right: 15%;
  animation: twinkle 3s ease-in-out infinite, float-1 6s ease-in-out infinite;
}

.star-2 {
  width: 30px;
  height: 30px;
  top: 70%;
  right: 25%;
  animation: twinkle 4s ease-in-out infinite 1s, float-2 8s ease-in-out infinite;
}

.star-3 {
  width: 35px;
  height: 35px;
  bottom: 25%;
  left: 20%;
  animation: twinkle 3.5s ease-in-out infinite 0.5s, float-3 7s ease-in-out infinite;
}

.circle-1 {
  width: 100px;
  height: 100px;
  border: 3px solid rgba(139, 92, 246, 0.3);
  background: transparent;
  top: 40%;
  left: 15%;
  animation: rotate-slow 20s linear infinite, float-2 9s ease-in-out infinite;
}

.circle-2 {
  width: 70px;
  height: 70px;
  border: 3px solid rgba(245, 158, 11, 0.3);
  background: transparent;
  bottom: 30%;
  right: 20%;
  animation: rotate-slow 15s linear infinite reverse, float-1 8s ease-in-out infinite;
}

@keyframes float-1 {
  0%, 100% {
    transform: translate(0, 0) rotate(0deg);
  }
  25% {
    transform: translate(10px, -15px) rotate(5deg);
  }
  50% {
    transform: translate(-5px, -25px) rotate(-5deg);
  }
  75% {
    transform: translate(-15px, -10px) rotate(3deg);
  }
}

@keyframes float-2 {
  0%, 100% {
    transform: translate(0, 0) rotate(0deg);
  }
  33% {
    transform: translate(-15px, 10px) rotate(-8deg);
  }
  66% {
    transform: translate(10px, -20px) rotate(8deg);
  }
}

@keyframes float-3 {
  0%, 100% {
    transform: translate(0, 0) scale(1);
  }
  50% {
    transform: translate(-10px, -30px) scale(1.1);
  }
}

@keyframes twinkle {
  0%, 100% {
    opacity: 0.6;
    transform: scale(1);
  }
  50% {
    opacity: 1;
    transform: scale(1.2);
  }
}

@keyframes rotate-slow {
  from {
    transform: rotate(0deg);
  }
  to {
    transform: rotate(360deg);
  }
}

.forgot-card {
  display: flex;
  background: rgba(255, 255, 255, 0.95);
  backdrop-filter: blur(10px);
  border-radius: 20px;
  overflow: hidden;
  box-shadow: 0 20px 60px rgba(0, 0, 0, 0.15);
  max-width: 760px;
  width: 100%;
  position: relative;
  z-index: 1;
}

.forgot-left {
  flex: 1;
  background: linear-gradient(135deg, #f3f0ff 0%, #e8deff 100%);
  padding: 38px;
  display: flex;
  align-items: center;
  justify-content: center;
  position: relative;
  overflow: hidden;
}

.character-image {
  width: 100%;
  height: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
  animation: gentle-bounce 3s ease-in-out infinite;
}

.character-image img {
  max-width: 138%;
  max-height: 126%;
  object-fit: contain;
  filter: drop-shadow(0 10px 30px rgba(139, 92, 246, 0.3));
}

@keyframes gentle-bounce {
  0%, 100% {
    transform: translateY(0px);
  }
  50% {
    transform: translateY(-15px);
  }
}

.forgot-right {
  flex: 1;
  padding: 52px 34px;
}

.title {
  font-size: 24px;
  font-weight: 700;
  color: #1f2937;
  margin-bottom: 8px;
}

.subtitle {
  color: #6b7280;
  margin-bottom: 28px;
  font-size: 14px;
}

.forgot-form {
  width: 100%;
}

.form-group {
  margin-bottom: 20px;
}

.form-group label {
  display: block;
  margin-bottom: 8px;
  color: #374151;
  font-size: 14px;
  font-weight: 500;
}

.form-group input {
  width: 100%;
  padding: 11px 14px;
  border: 1px solid #e5e7eb;
  border-radius: 8px;
  font-size: 14px;
  transition: all 0.3s;
}

.form-group input:focus {
  outline: none;
  border-color: #8b5cf6;
  box-shadow: 0 0 0 3px rgba(139, 92, 246, 0.1);
}

.reset-btn {
  width: 100%;
  padding: 12px;
  background: linear-gradient(135deg, #8b5cf6 0%, #7c3aed 100%);
  color: white;
  border: none;
  border-radius: 8px;
  font-size: 15px;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.3s;
  margin-top: 6px;
}

.reset-btn:hover:not(:disabled) {
  transform: translateY(-2px);
  box-shadow: 0 10px 30px rgba(139, 92, 246, 0.4);
}

.reset-btn:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.footer-links {
  margin-top: 20px;
  text-align: center;
  color: #6b7280;
  font-size: 13px;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
}

.login-link {
  color: #8b5cf6;
  text-decoration: none;
  font-weight: 500;
}

.login-link:hover {
  text-decoration: underline;
}

@media (max-width: 768px) {
  .forgot-card {
    flex-direction: column;
  }

  .forgot-left {
    min-height: 210px;
    padding: 28px;
  }

  .forgot-right {
    padding: 34px 24px;
  }

  .character-image img {
    max-width: 70%;
  }

  .floating-element {
    display: none;
  }
}
</style>
