/** 토스 계정 연결 세션과 연결 전 지도 사용 횟수를 기기에서 관리한다. */

const SESSION_KEY = "clearroute.auth-session.v1";
const MAP_USAGE_KEY = "clearroute.map-usage.v1";

export interface AuthSession {
  token: string;
  expiresAt: string;
}

function isSession(value: unknown): value is AuthSession {
  if (typeof value !== "object" || value === null) return false;
  const candidate = value as Partial<AuthSession>;
  return (
    typeof candidate.token === "string" &&
    candidate.token.length >= 16 &&
    candidate.token.length <= 256 &&
    typeof candidate.expiresAt === "string" &&
    Number.isFinite(Date.parse(candidate.expiresAt))
  );
}

export function loadAuthSession(): AuthSession | null {
  try {
    const raw = window.localStorage.getItem(SESSION_KEY);
    if (!raw) return null;
    const parsed: unknown = JSON.parse(raw);
    if (!isSession(parsed) || Date.parse(parsed.expiresAt) <= Date.now()) {
      window.localStorage.removeItem(SESSION_KEY);
      return null;
    }
    return parsed;
  } catch {
    return null;
  }
}

export function saveAuthSession(session: AuthSession) {
  if (!isSession(session)) return;
  try {
    window.localStorage.setItem(SESSION_KEY, JSON.stringify(session));
  } catch {
    // 세션을 보관하지 못하면 이번 연결을 지속하지 않는다.
  }
}

export function clearAuthSession() {
  try {
    window.localStorage.removeItem(SESSION_KEY);
  } catch {
    // 저장소를 쓸 수 없어도 앱은 계속 동작한다.
  }
}

export function readMapOpenCount(): number {
  try {
    const raw = Number(window.localStorage.getItem(MAP_USAGE_KEY) ?? "0");
    return Number.isInteger(raw) && raw >= 0 ? Math.min(raw, 2) : 0;
  } catch {
    return 0;
  }
}

/** 연결 전 지도 보기는 두 번까지 허용한다. 반환값은 이번 호출 뒤 누적 횟수다. */
export function recordMapOpen(): number {
  const next = Math.min(2, readMapOpenCount() + 1);
  try {
    window.localStorage.setItem(MAP_USAGE_KEY, String(next));
  } catch {
    // 저장소를 쓸 수 없으면 현재 세션의 화면 흐름만 유지한다.
  }
  return next;
}
