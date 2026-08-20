// 스크린샷 촬영 전용 설정.
// 운영 서버는 토스 도메인만 CORS 허용하므로, 로컬 촬영 시에는
// 개발 서버가 대신 요청을 중계해 브라우저 CORS 제약을 피한다.
// VITE_API_BASE_URL을 로컬 프록시 주소로 두어 데모 폴백이 아닌
// 실제 운영 데이터를 받아 촬영한다. 실제 빌드/배포에는 쓰지 않는다.
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

const TARGET = 'https://clearroute-api-production.up.railway.app'
const PORT = 5180

export default defineConfig({
  plugins: [react()],
  define: {
    'import.meta.env.VITE_API_BASE_URL': JSON.stringify(`http://localhost:${PORT}`),
  },
  server: {
    port: PORT,
    proxy: {
      '/api': {
        target: TARGET,
        changeOrigin: true,
        headers: { Origin: 'https://clearroute.web.tossmini.com' },
      },
    },
  },
})
