const apiBaseUrl = (process.env.VITE_API_BASE_URL ?? "").trim();
const demoAllowed = process.env.VITE_ALLOW_DEMO === "true";

if (demoAllowed) {
  console.warn(
    "Release environment check: demo build explicitly enabled. Do not upload this artifact.",
  );
  process.exit(0);
}

if (!apiBaseUrl) {
  console.error(
    "Release build blocked: VITE_API_BASE_URL must be a deployed HTTPS API URL.",
  );
  process.exit(1);
}

let parsed;
try {
  parsed = new URL(apiBaseUrl);
} catch {
  console.error("Release build blocked: VITE_API_BASE_URL is not a valid URL.");
  process.exit(1);
}

if (parsed.protocol !== "https:") {
  console.error("Release build blocked: VITE_API_BASE_URL must use HTTPS.");
  process.exit(1);
}

if (["localhost", "127.0.0.1", "::1"].includes(parsed.hostname)) {
  console.error(
    "Release build blocked: VITE_API_BASE_URL cannot point to localhost.",
  );
  process.exit(1);
}

console.log(
  `Release environment check: HTTPS API configured (${parsed.origin}).`,
);
