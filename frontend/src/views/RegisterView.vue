<template>
  <div class="register-container">
    <!-- 背景装饰元素 -->
    <div class="floating-element circle-1"></div>
    <div class="floating-element circle-2"></div>
    <div class="floating-element circle-3"></div>
    <div class="floating-element circle-4"></div>
    <div class="floating-element circle-5"></div>
    <div class="floating-element star-1">✦</div>
    <div class="floating-element star-2">✦</div>
    <div class="floating-element star-3">✦</div>
    <div class="floating-element star-4">✦</div>
    
    <div class="register-card">
      <div class="register-left">
        <div class="content-wrapper">
          <!-- 主行星 - 移到上方 -->
          <div class="planet"></div>
          
          <!-- 用户图片 -->
          <div class="user-image-container">
            <img src="@/images/registers.png" alt="User" class="user-image" />
          </div>
        </div>
      </div>
      
      <div class="register-right">
        <h2 class="title">用户注册</h2>
        <p class="subtitle">创建您的账户</p>
        
        <form ref="authForm" class="register-form auth-form" novalidate @submit.prevent="handleRegister" @input="handleFieldInput">
          <div class="form-group">
            <label>用户名</label>
            <input 
              v-model="registerForm.username" 
              type="text" 
              placeholder="请输入用户名"
              required
              minlength="3"
            />
          </div>
          
          <div class="form-group">
            <label>邮箱</label>
            <input 
              v-model="registerForm.email" 
              type="email" 
              placeholder="请输入邮箱"
              required
            />
          </div>
          
          <div class="form-group">
            <label>密码</label>
            <PasswordInput v-model="registerForm.password" placeholder="请输入密码" autocomplete="new-password" required :minlength="6" />
          </div>
          
          <div class="form-group">
            <label>确认密码</label>
            <PasswordInput v-model="confirmPassword" placeholder="请再次输入密码" autocomplete="new-password" required />
          </div>
          
          <button type="submit" class="register-btn" :disabled="loading">
            {{ loading ? '注册中...' : '立即注册' }}
          </button>
          
          <AuthNotice v-if="error" :message="error" />
          <AuthNotice v-if="success" :message="success" type="success" />
          
          <div class="footer-links">
            <span>已有账户?</span>
            <router-link to="/login" class="login-link">立即登录</router-link>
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
  name: 'RegisterPage',
  components: { AuthNotice, PasswordInput },
  data() {
    return {
      registerForm: {
        username: '',
        email: '',
        password: ''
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
    async handleRegister() {
      this.error = ''
      this.success = ''
      this.error = validateAuthForm(this.$refs.authForm)
      if (this.error) return
      
      // 验证密码
      if (this.registerForm.password !== this.confirmPassword) {
        this.error = '两次输入的密码不一致'
        return
      }
      
      if (this.registerForm.password.length < 6) {
        this.error = '密码长度至少为6位'
        return
      }
      
      this.loading = true
      
      try {
        const response = await api.register(this.registerForm)
        
        if (response.data) {
          this.success = '注册成功！正在跳转...'
          localStorage.setItem('isAuthenticated', 'true')
          localStorage.setItem('user', JSON.stringify(response.data.user))
          
          setTimeout(() => {
            this.$router.push('/home')
          }, 1500)
        }
      } catch (err) {
        if (err.response?.data) {
          const errors = err.response.data
          if (errors.username) {
            this.error = `用户名: ${errors.username[0]}`
          } else if (errors.email) {
            this.error = `邮箱: ${errors.email[0]}`
          } else if (errors.password) {
            this.error = `密码: ${errors.password[0]}`
          } else {
            this.error = '注册失败，请重试'
          }
        } else {
          this.error = '注册失败，请重试'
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

.register-container {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  background: linear-gradient(135deg, #dbeafe 0%, #bfdbfe 100%);
  padding: 20px;
  position: relative;
  overflow: hidden;
}

/* 背景漂浮装饰元素 */
.floating-element {
  position: absolute;
  border-radius: 50%;
  opacity: 0.6;
  z-index: 0;
}

.circle-1 {
  width: 80px;
  height: 80px;
  background: linear-gradient(135deg, #a78bfa, #8b5cf6);
  top: 10%;
  left: 8%;
  animation: float-slow 8s ease-in-out infinite;
}

.circle-2 {
  width: 60px;
  height: 60px;
  background: linear-gradient(135deg, #8ad7d6, #ccbf34);
  top: 25%;
  right: 12%;
  animation: float-medium 7s ease-in-out infinite 1s;
}

.circle-3 {
  width: 100px;
  height: 100px;
  background: linear-gradient(135deg, #f472b6, #ec4899);
  bottom: 15%;
  left: 10%;
  animation: float-slow 10s ease-in-out infinite 2s;
}

.circle-4 {
  width: 70px;
  height: 70px;
  background: linear-gradient(135deg, #34d399, #3abbb9);
  bottom: 25%;
  right: 15%;
  animation: float-medium 6s ease-in-out infinite 0.5s;
}

.circle-5 {
  width: 90px;
  height: 90px;
  background: linear-gradient(135deg, #cd7cbe, #4da5dc);
  top: 60%;
  right: 8%;
  animation: float-slow 9s ease-in-out infinite 1.5s;
}

.star-1, .star-2, .star-3, .star-4 {
  color: #fbbf24;
  font-size: 28px;
  animation: twinkle 3s ease-in-out infinite;
}

.star-1 {
  top: 15%;
  right: 20%;
  animation-delay: 0s;
}

.star-2 {
  top: 70%;
  left: 15%;
  animation-delay: 1s;
}

.star-3 {
  bottom: 20%;
  right: 25%;
  animation-delay: 2s;
}

.star-4 {
  top: 45%;
  left: 5%;
  animation-delay: 1.5s;
}

@keyframes float-slow {
  0%, 100% {
    transform: translateY(0px) translateX(0px) scale(1);
  }
  50% {
    transform: translateY(-30px) translateX(15px) scale(1.1);
  }
}

@keyframes float-medium {
  0%, 100% {
    transform: translateY(0px) translateX(0px) rotate(0deg);
  }
  50% {
    transform: translateY(-25px) translateX(-15px) rotate(180deg);
  }
}

@keyframes twinkle {
  0%, 100% {
    opacity: 0.3;
    transform: scale(1);
  }
  50% {
    opacity: 1;
    transform: scale(1.4);
  }
}

.register-card {
  display: flex;
  background: white;
  border-radius: 20px;
  overflow: hidden;
  box-shadow: 0 20px 60px rgba(0, 0, 0, 0.15);
  max-width: 760px;
  width: 100%;
  position: relative;
  z-index: 1;
  min-height: 220px; 
}

.register-left {
  flex: 1;
  background: linear-gradient(135deg, #dbeafe 0%, #93c5fd 100%);
  padding: 16px; /* 减少内边距 */
  display: flex;
  align-items: center;
  justify-content: center;
  position: relative;
  min-height: 320px; /* 降低最小高度，减少留白 */
}

.content-wrapper {
  position: relative;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  width: 100%;
  height: 120%;
}

.planet {
  width: 170px; /* 缩小行星尺寸 */
  height: 170px;
  background: linear-gradient(135deg, #60a5fa 0%, #3b82f6 100%);
  border-radius: 50%;
  position: absolute;
  top: 10%; /* 上移 */
  left: 35%; /* 左移 */
  transform: translateX(-50%);
  animation: planet-float 6s ease-in-out infinite;
  box-shadow: 0 20px 40px rgba(59, 130, 246, 0.3);
}

.planet::before {
  content: '';
  position: absolute;
  top: 30%;
  left: 20%;
  width: 52px;
  height: 52px;
  background: rgba(255, 255, 255, 0.3);
  border-radius: 50%;
}

.planet::after {
  content: '';
  position: absolute;
  bottom: 25%;
  right: 15%;
  width: 34px;
  height: 24px;
  background: rgba(255, 255, 255, 0.2);
  border-radius: 50%;
}

@keyframes planet-float {
  0%, 100% {
    transform: translateX(-50%) translateY(0px) rotate(0deg);
  }
  50% {
    transform: translateX(-50%) translateY(-20px) rotate(5deg);
  }
}

.login-right {
  flex: 1;
  padding: 52px 34px;
}
/* 用户图片 */
.user-image-container {
  width: 100%;
  height: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
  animation: gentle-bounce 3s ease-in-out infinite;
}

.user-image {
  max-width: 102%;
  max-height: 110%;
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

.register-right {
  flex: 1;
  padding: 52px 34px; /* 减少内边距 */
}

.title {
  font-size: 24px;
  font-weight: 700;
  color: #1f2937;
  margin-bottom: 8px;
}

.subtitle {
  color: #6b7280;
  margin-bottom: 22px;
  font-size: 14px;
}

.register-form {
  width: 100%;
}

.form-group {
  margin-bottom: 20px; 
}

.form-group label {
  display: block;
  margin-bottom: 6px;
  color: #374151;
  font-size: 14px;
  font-weight: 500;
}

.form-group input {
  width: 100%;
  padding: 10px 12px;
  border: 1px solid #e5e7eb;
  border-radius: 8px;
  font-size: 14px;
  transition: all 0.3s;
}

.form-group input:focus {
  outline: none;
  border-color: #3b82f6;
  box-shadow: 0 0 0 3px rgba(59, 130, 246, 0.1);
}

.register-btn {
  width: 100%;
  padding: 11px;
  background: linear-gradient(135deg, #3b82f6 0%, #2563eb 100%);
  color: white;
  border: none;
  border-radius: 8px;
  font-size: 15px;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.3s;
  margin-top: 4px; /* 减少按钮顶部间距 */
}

.register-btn:hover:not(:disabled) {
  transform: translateY(-2px);
  box-shadow: 0 10px 20px rgba(59, 130, 246, 0.3);
}

.register-btn:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.footer-links {
  margin-top: 14px; /* 减少底部链接间距 */
  text-align: center;
  color: #6b7280;
  font-size: 13px;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
}

.login-link {
  color: #3b82f6;
  text-decoration: none;
  font-weight: 500;
}

.login-link:hover {
  text-decoration: underline;
}

@media (max-width: 768px) {
  .register-card {
    flex-direction: column;
  }
  
  .register-left {
    min-height: 240px;
  }
  
  .planet {
    width: 130px;
    height: 130px;
  }
  
  .planet::before {
    width: 38px;
    height: 38px;
  }
  
  .planet::after {
    width: 26px;
    height: 22px;
  }
  
  .user-image {
    max-width: 70%;
  }
  
  .register-right {
    padding: 32px 22px;
  }
  
  /* 移动端调整背景元素 */
  .circle-1, .circle-3, .circle-5 {
    width: 50px;
    height: 50px;
  }
  
  .circle-2, .circle-4 {
    width: 40px;
    height: 40px;
  }
  
  .star-1, .star-2, .star-3, .star-4 {
    font-size: 20px;
  }
}
</style>
