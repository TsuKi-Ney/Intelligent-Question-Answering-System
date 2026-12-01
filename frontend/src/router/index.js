import { createRouter, createWebHistory } from 'vue-router'
const Login = () => import('../views/LoginView.vue')
const Register = () => import('../views/RegisterView.vue')
const ForgotPassword = () => import('../views/ForgotPasswordView.vue')
const Home = () => import('../views/HomeView.vue')

const routes = [
  {
    path: '/',
    redirect: '/login'
  },
  {
    path: '/login',
    name: 'LoginPage',
    component: Login
  },
  {
    path: '/register',
    name: 'RegisterPage',
    component: Register
  },
  {
    path: '/forgot-password',
    name: 'ForgotPasswordPage',
    component: ForgotPassword
  },
  {
    path: '/home',
    name: 'HomePage',
    component: Home,
    meta: { requiresAuth: true }
  },
  {
    path: '/:pathMatch(.*)*',
    redirect: '/login'
  }
]

const router = createRouter({
  history: createWebHistory(),
  routes
})

// 路由守卫
router.beforeEach((to, from, next) => {
  const isAuthenticated = localStorage.getItem('isAuthenticated')
  
  if (to.meta.requiresAuth && !isAuthenticated) {
    next('/login')
  } else if (
    (to.path === '/login' || to.path === '/register' || to.path === '/forgot-password') &&
    isAuthenticated
  ) {
    next('/home')
  } else {
    next()
  }
})

export default router
