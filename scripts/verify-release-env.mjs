import { existsSync, readFileSync } from "node:fs";
import { resolve } from "node:path";

function readEnvFile(path) {
  if (!existsSync(path)) return {};
  return Object.fromEntries(
    readFileSync(path, "utf8")
      .split(/\r?\n/)
      .map((line) => line.trim())
      .filter((line) => line && !line.startsWith("#") && line.includes("="))
      .map((line) => {
        const index = line.indexOf("=");
        return [line.slice(0, index).trim(), line.slice(index + 1).trim()];
      }),
  );
}

const localEnv = readEnvFile(resolve(".env.local"));
const apiBaseUrl = (process.env.VITE_API_BASE_URL ?? localEnv.VITE_API_BASE_URL ?? "").trim();
const demoValue = process.env.VITE_ALLOW_DEMO ?? localEnv.VITE_ALLOW_DEMO ?? "false";
const demoAllowed = demoValue === "true";
const testBannerId = "ait-ad-test-banner-id";
const adMode = (
  process.env.VITE_TOSS_BANNER_AD_MODE ??
  localEnv.VITE_TOSS_BANNER_AD_MODE ??
  "off"
).trim();
const bannerAdGroupId = (
  process.env.VITE_TOSS_BANNER_AD_GROUP_ID ??
  localEnv.VITE_TOSS_BANNER_AD_GROUP_ID ??
  ""
).trim();

if (demoAllowed) {
  console.error("Release build blocked: VITE_ALLOW_DEMO must be false.");
  process.exit(1);
}

let parsed;
try {
  parsed = new URL(apiBaseUrl);
} catch {
  console.error("Release build blocked: VITE_API_BASE_URL must be a deployed HTTPS API URL.");
  process.exit(1);
}

if (parsed.protocol !== "https:") {
  console.error("Release build blocked: VITE_API_BASE_URL must use HTTPS.");
  process.exit(1);
}

if (["localhost", "127.0.0.1", "::1"].includes(parsed.hostname)) {
  console.error("Release build blocked: VITE_API_BASE_URL cannot point to localhost.");
  process.exit(1);
}

if (!["off", "test", "live"].includes(adMode)) {
  console.error(
    "Release build blocked: VITE_TOSS_BANNER_AD_MODE must be off, test, or live.",
  );
  process.exit(1);
}

if (adMode === "off" && bannerAdGroupId) {
  console.error(
    "Release build blocked: remove VITE_TOSS_BANNER_AD_GROUP_ID when ad mode is off.",
  );
  process.exit(1);
}

if (adMode === "test" && bannerAdGroupId !== testBannerId) {
  console.error(
    `Release build blocked: test mode must use ${testBannerId}.`,
  );
  process.exit(1);
}

if (
  adMode === "live" &&
  (!bannerAdGroupId || bannerAdGroupId === testBannerId)
) {
  console.error(
    "Release build blocked: live mode requires a console-issued banner ad group ID.",
  );
  process.exit(1);
}

console.log(
  `Release environment check: HTTPS API configured (${parsed.origin}), banner ads ${adMode}.`,
);
