import { createApp } from 'vue'
import { createPinia } from 'pinia'
import ElementPlus from 'element-plus'
import zhCn from 'element-plus/es/locale/lang/zh-cn'
import * as ElementPlusIconsVue from '@element-plus/icons-vue'
import 'element-plus/dist/index.css'
import './styles/tokens.css'

import App from './App.vue'
import router from './router'
import { wsService } from './utils/websocket'
import { useAuthStore } from './stores/auth'

const app = createApp(App)

for (const [key, component] of Object.entries(ElementPlusIconsVue)) {
  app.component(key, component)
}

app.use(createPinia())
app.use(router)
app.use(ElementPlus, { locale: zhCn })

router.beforeEach(() => {
  const authStore = useAuthStore()
  if (authStore.isLoggedIn && !wsService.connected.value) {
    wsService.connect()
  }
  return true
})

app.mount('#app')
