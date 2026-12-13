import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// 컨테이너 안에서는 app-server 서비스 이름으로, 호스트에서 직접 띄우면 localhost 로 프록시한다.
const apiTarget = process.env.VITE_API_PROXY_TARGET ?? 'http://localhost:8000'

export default defineConfig({
  plugins: [react()],
  server: {
    host: '0.0.0.0',
    port: 5173,
    // WSL·Docker 바인드 마운트에서는 inotify 이벤트가 안 오는 경우가 있어 폴링으로 감시한다.
    watch: { usePolling: true },
    proxy: {
      '/api': {
        target: apiTarget,
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/api/, ''),
      },
    },
  },
})
