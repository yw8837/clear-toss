// 토스 없이 도는 웹 버전. 화면과 서버 호출은 토스 앱과 같은 코드를 쓴다.
//   개발: npm run dev:web      빌드: npm run build:web  (결과 dist-web/)
import { fileURLToPath } from "node:url";
import react from "@vitejs/plugin-react";
import { defineConfig, type Plugin } from "vite";

const path = (name: string) => fileURLToPath(new URL(name, import.meta.url));
const web = (name: string) => path(`./src/web/${name}`);

/** 토스용 index.html을 웹에 맞게 바꾼다. 웹에서는 화면 확대를 막지 않는다. */
function webHtml(): Plugin {
  return {
    name: "clearroute-web-html",
    transformIndexHtml: {
      order: "pre",
      handler: (html, { filename }) => {
        // 영어 찾기 화면은 처음부터 웹용이라 바꾸지 않는다.
        if (filename.endsWith("find.html")) return html;
        return html
          .replace(", maximum-scale=1.0, user-scalable=no", "")
          .replaceAll("클리어루트 · 장벽 없는 여행 도우미", "스텝프리 트립 · 턱과 계단을 미리 확인하는 여행")
          .replace("/src/main.tsx", "/src/web/main.tsx")
          .replace(
            "</head>",
            `  <link rel="manifest" href="/manifest.webmanifest" />
    <link rel="alternate" hreflang="en" href="/en/region" />
    <meta property="og:type" content="website" />
    <meta property="og:title" content="스텝프리 트립 · 턱과 계단을 미리 확인하는 여행" />
    <meta property="og:description" content="여행지 입구의 턱 높이와 문 폭을 보고, 내 휠체어가 들어갈 수 있는지 비교해요." />
  </head>`,
          );
      },
    },
  };
}

export default defineConfig({
  mode: "web",
  plugins: [webHtml(), react()],
  define: { "import.meta.env.VITE_TARGET": JSON.stringify("web") },
  resolve: {
    alias: {
      "@toss/tds-mobile": web("tds-mobile.tsx"),
      "@apps-in-toss/web-framework": web("toss-sdk.ts"),
    },
  },
  // 토스용 index.html을 훑다가 토스 패키지를 미리 묶지 않도록 시작 파일을 정해 둔다.
  optimizeDeps: { entries: ["src/web/main.tsx", "src/web/find.tsx"] },
  cacheDir: "node_modules/.vite-web",
  build: {
    outDir: "dist-web",
    rollupOptions: { input: [path("./index.html"), path("./en/find.html")] },
  },
});
