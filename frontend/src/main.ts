import { createApp } from 'vue'
import { ElAlert, ElButton, ElEmpty, ElInput, ElPagination, ElSkeleton, ElTag } from 'element-plus'
import 'element-plus/dist/index.css'
import './style.css'
import App from './App.vue'
import { router } from './router'

createApp(App)
  .use(router)
  .use(ElAlert)
  .use(ElButton)
  .use(ElEmpty)
  .use(ElInput)
  .use(ElPagination)
  .use(ElSkeleton)
  .use(ElTag)
  .mount('#app')
