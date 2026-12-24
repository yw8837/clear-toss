/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** 웹 버전 빌드에서만 "web"이다. */
  readonly VITE_TARGET?: "web";
}

declare module '*.css' {
  const content: Record<string, string>;
  export default content;
}
