// 웹 빌드에 토스 전용 코드가 섞이지 않았는지 확인한다.
import { readdirSync, readFileSync } from "node:fs";

const files = readdirSync("dist-web/assets").map((name) => `dist-web/assets/${name}`);
const text = files.map((file) => readFileSync(file, "utf8")).join("\n");
const html = readFileSync("dist-web/index.html", "utf8");
const problems = [];
if (!readFileSync("dist-web/en/find.html", "utf8").includes('lang="en"')) problems.push("영어 찾기 화면이 없어요.");
if (/TossAds\.initialize|ReactNativeWebView|tds-mobile/.test(text)) problems.push("토스 SDK 코드가 들어 있어요.");
if (html.includes("user-scalable=no")) problems.push("웹에서는 화면 확대를 막으면 안 돼요.");
if (!html.includes("manifest.webmanifest")) problems.push("웹 매니페스트 연결이 없어요.");
if (/클리어루트/.test(text + html)) problems.push("웹에 옛 이름이 남아 있어요.");
if (problems.length) {
  console.error(problems.join("\n"));
  process.exit(1);
}
console.log("웹 빌드 확인: 토스 전용 코드 없음, 화면 확대 가능.");
