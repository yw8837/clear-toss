import { NEEDS_OPTIONS, type Need } from "../types";

/** 진입 경로를 해석해 첫 화면을 정한다.
 *
 * 앱인토스 콘솔의 주요 기능은 `intoss://clearroute/{경로}` 주소로 등록한다.
 * 출시 전 테스트는 `intoss-private://appsintoss/{경로}?_deploymentId=...` 형태를 쓴다.
 * 일반 웹 브라우저에서는 `/경로` 또는 `?screen=경로`로 같은 화면을 열 수 있어
 * 플랫폼이 바뀌어도 화면 코드는 그대로 쓸 수 있다.
 */

/** 콘솔 주요 기능으로 등록할 수 있는 진입 경로다. */
export const ENTRY_PATHS = ["check", "report", "guide"] as const;

export type EntryPath = (typeof ENTRY_PATHS)[number];

/** 앱인토스 콘솔 주요 기능 URL에 그대로 입력할 값이다. */
export const FEATURE_URLS: Record<EntryPath, string> = {
  check: "intoss://clearroute/check",
  report: "intoss://clearroute/report",
  guide: "intoss://clearroute/guide",
};

function isEntryPath(value: string): value is EntryPath {
  return (ENTRY_PATHS as readonly string[]).includes(value);
}

/** 스킴·URL 문자열에서 첫 경로 조각을 뽑는다. */
function readPathSegment(raw: string): string {
  const trimmed = raw.trim();
  if (!trimmed) return "";

  // intoss://clearroute/check 또는 intoss-private://appsintoss/check?_deploymentId=...
  const schemeMatch = /^[a-z][a-z0-9+.-]*:\/\/([^/?#]*)(\/[^?#]*)?/i.exec(
    trimmed,
  );
  if (schemeMatch) {
    const path = schemeMatch[2] ?? "";
    const segments = path.split("/").filter(Boolean);
    if (segments.length > 0) return decodeURIComponent(segments[0]);

    // 경로가 없으면 screen 쿼리를 확인한다.
    const queryIndex = trimmed.indexOf("?");
    if (queryIndex >= 0) {
      const params = new URLSearchParams(trimmed.slice(queryIndex + 1));
      return (params.get("screen") ?? "").trim();
    }
    return "";
  }

  // 일반 웹 경로: /check 또는 check
  const segments = trimmed.split("?")[0].split("/").filter(Boolean);
  return segments.length > 0 ? decodeURIComponent(segments[0]) : "";
}

/** 문자열 하나를 진입 경로로 해석한다. 해석할 수 없으면 null이다. */
export function parseEntryPath(
  raw: string | null | undefined,
): EntryPath | null {
  if (!raw) return null;
  const segment = readPathSegment(raw).toLowerCase();
  return isEntryPath(segment) ? segment : null;
}

/** 현재 실행 환경에서 진입 경로를 찾는다. */
export function resolveEntryPath(schemeUrl?: string | null): EntryPath | null {
  const fromScheme = parseEntryPath(schemeUrl);
  if (fromScheme) return fromScheme;

  if (typeof window === "undefined") return null;

  const { pathname, search } = window.location;
  const fromQuery = parseEntryPath(new URLSearchParams(search).get("screen"));
  if (fromQuery) return fromQuery;

  return parseEntryPath(pathname);
}

/** 공유 링크에 담는 값은 가는 곳과 조건뿐이다. 출발 장소와 내 조건 치수는 넣지 않는다. */
export function sharedTripPath(region: string, needs: Need): string {
  return `/?${new URLSearchParams({ region, needs })}`;
}

/** 공유 링크로 들어왔으면 가는 곳과 조건을 돌려준다. */
export function readSharedTrip(
  search: string,
): { region: string; needs: Need } | null {
  const params = new URLSearchParams(search);
  const region = (params.get("region") ?? "").trim();
  const needs = params.get("needs") as Need;
  if (region.length < 2 || region.length > 80) return null;
  return NEEDS_OPTIONS.includes(needs) ? { region, needs } : null;
}

export type VisitSource = "direct" | "place" | "region" | "share";

/** 어느 길로 들어왔는지. 검색 페이지에서 온 링크에는 from이 붙고, 공유 링크에는 가는 곳만 있다. */
export function readVisitSource(search: string): VisitSource {
  const params = new URLSearchParams(search);
  const from = params.get("from");
  if (from === "place" || from === "region") return from;
  return params.has("region") ? "share" : "direct";
}

/** 제보 목록이나 시설 관리 페이지에서 고른 장소. 시설 쪽 링크에만 by=facility가 붙는다. */
export function readMeasureLink(search: string): {
  place: { 콘텐츠ID: string; 이름: string; 주소: string };
  byFacility: boolean;
} | null {
  const params = new URLSearchParams(search);
  const id = params.get("measure") ?? "";
  const name = (params.get("name") ?? "").trim();
  const address = (params.get("address") ?? "").trim();
  if (
    !/^\d{1,20}$/.test(id) ||
    !name ||
    name.length > 80 ||
    address.length > 160
  )
    return null;
  return {
    place: { 콘텐츠ID: id, 이름: name, 주소: address },
    byFacility: params.get("by") === "facility",
  };
}
