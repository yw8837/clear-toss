import { defineConfig } from '@apps-in-toss/web-framework/config';

/**
 * 출시 전 앱인토스 콘솔에 등록한 appName과 반드시 동일하게 맞추세요.
 * 이 파일만 플랫폼 설정을 보유합니다. 나머지 앱 코드는 표준 React/REST입니다.
 */
export default defineConfig({
  appName: 'clearroute',
  brand: {
    displayName: '클리어루트',
    primaryColor: '#247CFF',
    // 콘솔에 업로드한 앱 아이콘의 공개 URL을 확정한 뒤 입력하세요.
    icon: '',
  },
  web: {
    host: 'localhost',
    port: 5173,
    commands: {
      dev: 'vite --host 0.0.0.0',
      build: 'vite build',
    },
  },
  permissions: [],
  outdir: 'dist',
});