import { defineConfig } from '@apps-in-toss/web-framework/config';

// SDK 3.0.3의 타입 선언에는 공식 설정 문서의 brand.displayName/icon이 빠져
// 있지만, CLI는 이 값을 번들 메타데이터에 그대로 직렬화한다.
type ClearRouteConfig = Parameters<typeof defineConfig>[0] & {
  brand: {
    displayName: string;
    primaryColor: string;
    icon: string;
  };
  web: {
    host: string;
    port: number;
    commands: {
      dev: string;
      build: string;
    };
  };
  outdir: string;
};

/**
 * 출시 전 앱인토스 콘솔에 등록한 appName과 반드시 동일하게 맞추세요.
 * 이 파일만 플랫폼 설정을 보유합니다. 나머지 앱 코드는 표준 React/REST입니다.
 */
const config: ClearRouteConfig = {
  appName: 'clearroute',
  brand: {
    displayName: '클리어루트',
    primaryColor: '#247CFF',
    // clearroute 앱의 배포 호스트에서 제공하는 600x600 로고입니다.
    // 콘솔에서 별도 아이콘 URL을 발급하면 그 URL로 교체하세요.
    icon: 'https://clearroute.web.tossmini.com/clearroute-icon-600.png',
  },
  web: {
    host: 'localhost',
    port: 5173,
    commands: {
      dev: 'vite --host 0.0.0.0',
      build: 'vite build',
    },
  },
  // 서비스에 필요 없는 웹뷰 제스처를 줄여 화면 동작을 예측 가능하게 만든다.
  webView: {
    bounces: false,
    pullToRefreshEnabled: false,
    overScrollMode: 'never',
    allowsInlineMediaPlayback: false,
    mediaPlaybackRequiresUserAction: true,
  },
  permissions: [],
  outdir: 'dist',
};

export default defineConfig(config);
