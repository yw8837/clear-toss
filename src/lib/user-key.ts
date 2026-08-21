/** 익명 사용자 식별키를 기기에 보관한다.
 *
 * 앱인토스 비게임 미니앱은 로그인 없이 `User.getAnonymousKey`로 사용자를 식별한다.
 * 값이 없거나 발급에 실패해도 앱의 모든 기능은 그대로 동작해야 한다.
 */
import { fetchAnonymousUserKey } from "./platform";

const USER_KEY = "clearroute.user-key.v1";

function isValidKey(value: unknown): value is string {
  return typeof value === "string" && value.length > 0 && value.length <= 512;
}

/** 저장해 둔 사용자 식별키를 읽는다. 없으면 null이다. */
export function readStoredUserKey(): string | null {
  try {
    const value = window.localStorage.getItem(USER_KEY);
    return isValidKey(value) ? value : null;
  } catch {
    return null;
  }
}

function writeStoredUserKey(hash: string) {
  try {
    window.localStorage.setItem(USER_KEY, hash);
  } catch {
    // 저장 공간을 쓸 수 없어도 이번 세션에서는 그대로 사용한다.
  }
}

/** 사용자 식별키를 확보한다.
 *
 * 이미 저장된 값이 있으면 그대로 쓰고, 없으면 앱인토스에서 새로 발급받아 저장한다.
 * 토스 앱 밖이거나 지원하지 않는 버전이면 null을 돌려주고 조용히 넘어간다.
 */
export async function ensureUserKey(): Promise<string | null> {
  const stored = readStoredUserKey();
  if (stored !== null) return stored;

  const issued = await fetchAnonymousUserKey();
  if (issued === null) return null;

  writeStoredUserKey(issued);
  return issued;
}
