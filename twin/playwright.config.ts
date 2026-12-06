import {defineConfig} from '@playwright/test'
export default defineConfig({
  testDir:'tests',timeout:180000,workers:1,
  use:{baseURL:process.env.BASE_URL||'http://127.0.0.1:4173',viewport:{width:1280,height:720},launchOptions:{args:['--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist']}},
  webServer:process.env.BASE_URL?undefined:{command:'npm run build && npm run preview -- --host 127.0.0.1 --port 4173 --strictPort',url:'http://127.0.0.1:4173',reuseExistingServer:false}
})
