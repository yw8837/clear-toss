/** 플랫폼 기능을 한곳에 격리한다.
 *
 * 토스 외 일반 웹뷰·브라우저로 이전하더라도 도메인 화면 코드는 수정할 필요가 없다.
 * 앱인토스 SDK는 정적 import 대신 동적 import로 불러 실패해도 앱이 멈추지 않게 한다.
 */

const SHARE_LINK_PATH = "intoss://clearroute";

type AppsInTossModule = typeof import("@apps-in-toss/web-framework");

let modulePromise: Promise<AppsInTossModule | null> | null = null;

async function loadSdk(): Promise<AppsInTossModule | null> {
  if (modulePromise === null) {
    modulePromise = import("@apps-in-toss/web-framework").catch(() => null);
  }
  return modulePromise;
}

/** 토스 앱 안에서 실행 중인지 확인한다. 판단할 수 없으면 false다. */
export async function isInsideToss(): Promise<boolean> {
  const sdk = await loadSdk();
  try {
    return sdk?.Environment?.environment === "toss";
  } catch {
    return false;
  }
}

/** 앱에 처음 진입할 때 사용한 스킴 URL을 읽는다. */
export async function readInitialSchemeUrl(): Promise<string | null> {
  const sdk = await loadSdk();
  try {
    const url = sdk?.Environment?.initialURL;
    return typeof url === "string" && url.length > 0 ? url : null;
  } catch {
    return null;
  }
}

/** 비게임 미니앱 익명 사용자 식별키를 발급받는다.
 *
 * 성공하면 hash 문자열을, 미지원·오류·앱 밖 환경에서는 null을 돌려준다.
 * 호출 실패가 앱 사용을 막지 않도록 모든 예외를 흡수한다.
 */
export async function fetchAnonymousUserKey(): Promise<string | null> {
  const sdk = await loadSdk();
  if (!sdk) return null;

  try {
    const user = sdk.User;
    if (typeof user?.getAnonymousKey !== "function") return null;
    if (
      typeof user.getAnonymousKey.isSupported === "function" &&
      !user.getAnonymousKey.isSupported()
    ) {
      return null;
    }

    const result = await user.getAnonymousKey();
    if (result && typeof result === "object" && "hash" in result) {
      const { hash } = result as { hash?: unknown };
      return typeof hash === "string" && hash.length > 0 ? hash : null;
    }
    return null;
  } catch {
    // 지원하지 않는 앱 버전이거나 일시적 오류다. 앱 기능에는 영향을 주지 않는다.
    return null;
  }
}

/** 앱으로 다시 들어올 수 있는 공유 링크를 만든다. 실패하면 null이다. */
async function createTossShareLink(path: string): Promise<string | null> {
  const sdk = await loadSdk();
  if (!sdk) return null;

  try {
    if (typeof sdk.Share?.createLink === "function") {
      const link = await sdk.Share.createLink({ path });
      return typeof link === "string" && link.length > 0 ? link : null;
    }
    return null;
  } catch {
    return null;
  }
}

async function sendTossMessage(message: string): Promise<boolean> {
  const sdk = await loadSdk();
  if (!sdk) return false;

  try {
    if (typeof sdk.Share?.sendMessage === "function") {
      await sdk.Share.sendMessage({ message });
      return true;
    }
    return false;
  } catch {
    return false;
  }
}

/** 확인한 정보를 공유한다.
 *
 * 토스 앱에서는 다시 미니앱으로 들어올 수 있는 `intoss://` 링크를 본문에 담는다.
 * 그 밖의 환경에서는 웹 공유 시트나 클립보드로 대체한다.
 */
export async function shareText(title: string, text: string) {
  const link = await createTossShareLink(SHARE_LINK_PATH);
  const body = link ? `${text}\n\n${link}` : text;

  if (link && (await sendTossMessage(`${title}\n${body}`))) {
    return;
  }

  if (navigator.share) {
    await navigator.share({ title, text: body });
    return;
  }
  if (navigator.clipboard?.writeText) {
    await navigator.clipboard.writeText(`${title}\n${body}`);
    return;
  }
  throw new Error("이 환경에서는 공유 또는 클립보드 기능을 사용할 수 없어요.");
}

/** 지도처럼 서비스 이용에 필요한 외부 링크를 연다. */
export async function openExternal(url: string) {
  const sdk = await loadSdk();
  try {
    if (typeof sdk?.Device?.openURL === "function") {
      await sdk.Device.openURL(url);
      return;
    }
  } catch {
    // SDK 호출이 막히면 표준 방식으로 되돌린다.
  }
  window.open(url, "_blank", "noopener,noreferrer");
}
