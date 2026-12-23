import type {
  Coverage,
  FieldCheckDraft,
  FieldCheckReceipt,
  FieldCheckStatus,
  Place,
  ReportProgram,
  RecommendationResponse,
  ReportDraft,
  ReportReceipt,
  SavedAlerts,
  SavedRoute,
  TripRequest,
  TripResult,
} from "../types";
import { readVisitSource } from "./entry";
import { loadSavedRoutes, reporterKey, saveSavedRoutes } from "./storage";

const rawApiBaseUrl = (import.meta.env.VITE_API_BASE_URL ?? "").trim();
const apiBaseUrl = rawApiBaseUrl.replace(/\/$/, "");
const demoAllowed =
  import.meta.env.DEV || import.meta.env.VITE_ALLOW_DEMO === "true";

/** 이용약관과 개인정보 처리방침은 서버가 보여준다. */
export const legalUrl = (page: "terms" | "privacy") => `${apiBaseUrl}/${page}`;

function validateApiBaseUrl() {
  if (!apiBaseUrl) {
    if (!demoAllowed) {
      throw new Error(
        "서비스 API가 설정되지 않았어요. 잠시 후 다시 시도해 주세요.",
      );
    }
    return;
  }

  try {
    const url = new URL(apiBaseUrl);
    const httpAllowed = import.meta.env.DEV && url.protocol === "http:";
    if (url.protocol !== "https:" && !httpAllowed) {
      throw new Error("서비스 API는 HTTPS 주소여야 합니다.");
    }
  } catch (error) {
    if (error instanceof Error && error.message.includes("HTTPS")) throw error;
    throw new Error("서비스 API 주소가 올바르지 않아요.");
  }
}

const demoData: TripResult = {
  지역: "서울",
  요청_니즈: "휠체어",
  안내: "연결 전 미리보기입니다. 실제 운영에서는 공공데이터와 현재 갱신 상태를 바탕으로 결과가 표시됩니다.",
  여행일_날씨: { 하늘: "맑음", 최저기온: "18", 최고기온: "26", 강수확률: "10" },
  교통거점: [{ 종류: "지하철", 이름: "서울역", 거리_m: 420 }],
  추천_관광지: [
    {
      이름: "서울로7017",
      주소: "서울특별시 중구 한강대로 405",
      안심포인트: ["엘리베이터", "장애인 화장실", "대중교통 접근"],
      검증항목수: 3,
      검증: "공공데이터 예시",
      시설상태: [
        {
          항목: "restroom",
          이름: "장애인 화장실",
          내용: "있음",
          상태: "available",
        },
      ],
      좌표: { x: "126.9726", y: "37.5562" },
      허브_km: 0.6,
      허브_분: 4,
    },
    {
      이름: "국립중앙박물관",
      주소: "서울특별시 용산구 서빙고로 137",
      안심포인트: ["휠체어 접근", "장애인 주차", "장애인 화장실"],
      검증항목수: 3,
      검증: "공공데이터 예시",
      시설상태: [
        {
          항목: "restroom",
          이름: "장애인 화장실",
          내용: "있음",
          상태: "available",
        },
      ],
      좌표: { x: "126.9802", y: "37.5240" },
      허브_km: 4.3,
      허브_분: 15,
    },
    {
      이름: "용산가족공원",
      주소: "서울특별시 용산구 서빙고로 185",
      안심포인트: ["무장애 동선", "휴식 공간", "장애인 화장실"],
      검증항목수: 3,
      검증: "공공데이터 예시",
      시설상태: [
        {
          항목: "restroom",
          이름: "장애인 화장실",
          내용: "있음",
          상태: "available",
        },
      ],
      허브_km: 4.8,
      허브_분: 18,
    },
    {
      // 실측과 주의 문장은 실제 장소에 붙이지 않는다. 화면 확인용 가상 장소다.
      이름: "예시 문화관",
      주소: "실제 장소가 아닌 화면 예시",
      안심포인트: ["장애인 화장실", "엘리베이터"],
      검증항목수: 2,
      검증: "화면 예시",
      주의사항: ["대중교통 접근: 정류장에서 오는 길에 경사가 있음"],
      시설상태: [
        {
          항목: "restroom",
          이름: "장애인 화장실",
          내용: "있음",
          상태: "available",
        },
        {
          항목: "elevator",
          이름: "엘리베이터",
          내용: "있음",
          상태: "available",
        },
      ],
      실측: {
        entrance_step: { 값: 0, 확인일: "2026-12-10", 확인자: "surveyor" },
        entrance_door_width: {
          값: 120,
          확인일: "2026-12-10",
          확인자: "surveyor",
        },
        toilet_accessible: {
          값: true,
          확인일: "2026-12-10",
          확인자: "surveyor",
        },
        toilet_door_width: { 값: 90, 확인일: "2026-12-10", 확인자: "surveyor" },
        elevator: { 값: true, 확인일: "2026-12-10", 확인자: "surveyor" },
      },
      실측_확인일: "2026-12-10",
      허브_km: 5.1,
      허브_분: 20,
    },
  ],
  추천_숙박: [
    {
      이름: "서울역 인근 숙소",
      주소: "서울특별시 중구",
      거리_m: 640,
      좌표: { x: "126.9715", y: "37.5551" },
      안심포인트: ["엘리베이터", "장애인 객실"],
      검증항목수: 2,
      검증: "한국관광공사 무장애 여행정보",
      목적지상태: "verified",
    },
    {
      이름: "남대문 인근 숙소",
      주소: "서울특별시 중구",
      거리_m: 1200,
      좌표: { x: "126.9762", y: "37.5600" },
      안심포인트: [],
      검증항목수: 0,
      검증: "카카오 로컬 숙박 검색 · 접근성 미확인",
      목적지상태: "not_verified",
    },
  ],
  코스_동선: [
    { from: "서울로7017", to: "국립중앙박물관", 거리_m: 4700, 소요_분: 18 },
    { from: "국립중앙박물관", to: "용산가족공원", 거리_m: 1200, 소요_분: 5 },
  ],
  장애인콜택시: [
    {
      센터: "서울 장애인콜택시",
      예약전화: "1588-4388",
      휠체어차량: "운영 정보는 출발 전 확인",
    },
  ],
};

function coverageOf(data: TripResult): Coverage {
  if (data.지역_후보?.length) return "ambiguous";
  const places = data.추천_관광지 ?? [];
  if (places[0]?.목적지상태 === "not_verified") return "empty";
  // 특정 목적지를 찾아낸 경우는 결과가 1건이어도 성공이다.
  // 개수가 적다는 이유로 '정보가 부족하다'고 안내하면 사실과 어긋난다.
  if (places[0]?.목적지상태 === "verified") return "ok";
  if (places.length >= 2) return "ok";
  if (places.length === 1) return "partial";
  if (data.교통거점?.length || data.장애인콜택시?.length) return "empty";
  return "not_found";
}

function withDemoMeta(data: TripResult): RecommendationResponse {
  return {
    data,
    meta: {
      mode: "demo",
      updatedAt: new Date().toISOString(),
      source: "로컬 미리보기",
      coverage: coverageOf(data),
      placeCount: data.추천_관광지?.length ?? 0,
    },
  };
}

async function readError(response: Response, fallback: string): Promise<Error> {
  const payload = await response.json().catch(() => null);
  const detail =
    payload && typeof payload.detail === "string" ? payload.detail : fallback;
  return new Error(detail);
}

function authHeaders(token: string): HeadersInit {
  return {
    Accept: "application/json",
    Authorization: `Bearer ${token}`,
    "Content-Type": "application/json",
  };
}

export interface AuthStatus {
  loginEnabled: boolean;
  messagingEnabled: boolean;
}

export interface ConnectedSession {
  sessionToken: string;
  expiresAt: string;
}

export async function getAuthStatus(): Promise<AuthStatus> {
  validateApiBaseUrl();
  if (!apiBaseUrl) {
    return { loginEnabled: import.meta.env.DEV, messagingEnabled: false };
  }
  const response = await fetch(`${apiBaseUrl}/api/v1/auth/status`, {
    headers: { Accept: "application/json" },
  });
  if (!response.ok)
    throw await readError(response, "계정 연결 상태를 확인하지 못했어요.");
  const payload = await response.json();
  return {
    loginEnabled: payload?.data?.loginEnabled === true,
    messagingEnabled: payload?.data?.messagingEnabled === true,
  };
}

export async function exchangeTossLogin(
  authorizationCode: string,
  referrer: "DEFAULT" | "SANDBOX",
): Promise<ConnectedSession> {
  validateApiBaseUrl();
  if (!apiBaseUrl && import.meta.env.DEV) {
    return {
      sessionToken: `demo-session-${crypto.randomUUID()}`,
      expiresAt: new Date(Date.now() + 24 * 60 * 60 * 1000).toISOString(),
    };
  }
  const response = await fetch(`${apiBaseUrl}/api/v1/auth/toss/exchange`, {
    method: "POST",
    headers: { Accept: "application/json", "Content-Type": "application/json" },
    body: JSON.stringify({ authorizationCode, referrer }),
  });
  if (!response.ok)
    throw await readError(response, "토스 계정을 연결하지 못했어요.");
  const payload = await response.json();
  if (!payload?.data?.sessionToken || !payload?.data?.expiresAt) {
    throw new Error("계정 연결 결과가 올바르지 않아요.");
  }
  return payload.data as ConnectedSession;
}

export async function verifyAuthSession(token: string): Promise<boolean> {
  validateApiBaseUrl();
  if (!apiBaseUrl && import.meta.env.DEV)
    return token.startsWith("demo-session-");
  const response = await fetch(`${apiBaseUrl}/api/v1/auth/session`, {
    headers: authHeaders(token),
  });
  return response.ok;
}

export async function disconnectAuthSession(token: string): Promise<void> {
  validateApiBaseUrl();
  if (!apiBaseUrl && import.meta.env.DEV) return;
  const response = await fetch(`${apiBaseUrl}/api/v1/auth/session`, {
    method: "DELETE",
    headers: authHeaders(token),
  });
  if (!response.ok)
    throw await readError(response, "계정 연결을 해제하지 못했어요.");
}

export async function fetchSavedTrips(token: string): Promise<SavedRoute[]> {
  validateApiBaseUrl();
  if (!apiBaseUrl && import.meta.env.DEV) return loadSavedRoutes();
  const response = await fetch(`${apiBaseUrl}/api/v1/saved-trips`, {
    headers: authHeaders(token),
  });
  if (!response.ok)
    throw await readError(response, "저장한 여행을 불러오지 못했어요.");
  const payload = await response.json();
  return Array.isArray(payload?.data) ? (payload.data as SavedRoute[]) : [];
}

export async function createSavedTrip(
  token: string,
  item: SavedRoute,
  alerts: SavedAlerts,
): Promise<SavedRoute> {
  validateApiBaseUrl();
  if (!apiBaseUrl && import.meta.env.DEV) {
    const saved = [
      { ...item, alerts },
      ...loadSavedRoutes().filter((row) => row.id !== item.id),
    ].slice(0, 20);
    saveSavedRoutes(saved);
    return saved[0];
  }
  const response = await fetch(`${apiBaseUrl}/api/v1/saved-trips`, {
    method: "POST",
    headers: authHeaders(token),
    body: JSON.stringify({
      id: item.id,
      request: item.request,
      result: item.result,
      weatherAlert: alerts.weather,
      placeAlert: alerts.place,
      notificationAgreed: alerts.agreed,
    }),
  });
  if (!response.ok)
    throw await readError(response, "여행을 저장하지 못했어요.");
  const payload = await response.json();
  return payload.data as SavedRoute;
}

export async function deleteSavedTrip(
  token: string,
  id: string,
): Promise<void> {
  validateApiBaseUrl();
  if (!apiBaseUrl && import.meta.env.DEV) {
    saveSavedRoutes(loadSavedRoutes().filter((item) => item.id !== id));
    return;
  }
  const response = await fetch(
    `${apiBaseUrl}/api/v1/saved-trips/${encodeURIComponent(id)}`,
    {
      method: "DELETE",
      headers: authHeaders(token),
    },
  );
  if (!response.ok)
    throw await readError(response, "저장한 여행을 지우지 못했어요.");
}

export async function updateSavedTripAlerts(
  token: string,
  id: string,
  alerts: SavedAlerts,
): Promise<SavedRoute> {
  validateApiBaseUrl();
  if (!apiBaseUrl && import.meta.env.DEV) {
    const items = loadSavedRoutes().map((item) =>
      item.id === id ? { ...item, alerts } : item,
    );
    saveSavedRoutes(items);
    const found = items.find((item) => item.id === id);
    if (!found) throw new Error("저장한 여행을 찾지 못했어요.");
    return found;
  }
  const response = await fetch(
    `${apiBaseUrl}/api/v1/saved-trips/${encodeURIComponent(id)}/alerts`,
    {
      method: "PATCH",
      headers: authHeaders(token),
      body: JSON.stringify(alerts),
    },
  );
  if (!response.ok)
    throw await readError(response, "알림 설정을 저장하지 못했어요.");
  const payload = await response.json();
  return payload.data as SavedRoute;
}

export async function recommendTrip(
  request: TripRequest,
): Promise<RecommendationResponse> {
  validateApiBaseUrl();
  if (!apiBaseUrl) {
    await new Promise((resolve) => window.setTimeout(resolve, 450));
    return withDemoMeta({
      ...demoData,
      지역: request.region || demoData.지역,
      요청_니즈: request.needs,
    });
  }

  const params = new URLSearchParams({
    region: request.region,
    needs: request.needs,
  });
  // 세부 조건은 서버 결과를 좁히지 않고 화면 정렬에만 쓰지만,
  // 나중에 서버가 참고할 수 있도록 함께 전달한다.
  if (request.details?.length) params.set("details", request.details.join(","));
  if (request.origin) params.set("origin", request.origin);
  if (request.date) params.set("date", request.date.replace(/-/g, ""));

  const controller = new AbortController();
  const timeout = window.setTimeout(() => controller.abort(), 35000);
  try {
    const response = await fetch(
      `${apiBaseUrl}/api/v1/trips/recommend?${params.toString()}`,
      {
        headers: { Accept: "application/json" },
        signal: controller.signal,
      },
    );
    if (!response.ok)
      throw new Error(
        "지금은 코스를 만들 수 없어요. 잠시 후 다시 시도해 주세요.",
      );

    const payload = (await response.json()) as Partial<RecommendationResponse>;
    if (
      !payload.data ||
      !Array.isArray(payload.data.추천_관광지) ||
      !payload.meta
    ) {
      throw new Error("추천 데이터 형식이 올바르지 않아요.");
    }
    const result = payload as RecommendationResponse;
    if (!result.meta.coverage) {
      result.meta.coverage = coverageOf(result.data);
      result.meta.placeCount = result.data.추천_관광지?.length ?? 0;
    }
    return result;
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") {
      throw new Error("응답이 늦어지고 있어요. 잠시 후 다시 시도해 주세요.");
    }
    if (error instanceof TypeError) {
      throw new Error(
        "서버에 연결하지 못했어요. 인터넷 연결을 확인하고 다시 시도해 주세요.",
      );
    }
    throw error;
  } finally {
    window.clearTimeout(timeout);
  }
}

export interface ReportLocation {
  name: string;
  address: string;
  x: string;
  y: string;
}

/** 제보자가 지도에서 장소를 찾아 선택할 수 있게 한다. */
export async function searchReportLocations(
  query: string,
): Promise<ReportLocation[]> {
  validateApiBaseUrl();
  const cleanQuery = query.trim();
  if (cleanQuery.length < 2) {
    throw new Error("장소명 또는 주소를 두 글자 이상 입력해 주세요.");
  }
  if (!apiBaseUrl) {
    throw new Error("지도 검색은 운영 앱에서 사용할 수 있어요.");
  }

  const controller = new AbortController();
  // 미사용 시 정지되는 API 컨테이너의 재시작 시간도 기다린다.
  const timeout = window.setTimeout(() => controller.abort(), 35000);
  try {
    const response = await fetch(
      `${apiBaseUrl}/api/v1/report-locations/search?${new URLSearchParams({ query: cleanQuery }).toString()}`,
      { headers: { Accept: "application/json" }, signal: controller.signal },
    );
    const payload = await response.json().catch(() => null);
    if (!response.ok) {
      const detail =
        payload && typeof payload.detail === "string"
          ? payload.detail
          : "지금은 지도 검색을 사용할 수 없어요. 주소를 직접 입력해 주세요.";
      throw new Error(detail);
    }
    return Array.isArray(payload?.data)
      ? payload.data.filter(
          (item: unknown): item is ReportLocation =>
            typeof item === "object" &&
            item !== null &&
            typeof (item as ReportLocation).name === "string" &&
            typeof (item as ReportLocation).address === "string",
        )
      : [];
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") {
      throw new Error(
        "지도 검색 응답이 늦어지고 있어요. 잠시 후 다시 시도해 주세요.",
      );
    }
    if (error instanceof TypeError) {
      throw new Error(
        "서버에 연결하지 못했어요. 인터넷 연결을 확인하고 다시 시도해 주세요.",
      );
    }
    throw error;
  } finally {
    window.clearTimeout(timeout);
  }
}

export const REPORT_PHOTO_LIMIT = 3;
export const REPORT_PHOTO_MAX_BYTES = 5 * 1024 * 1024;

/** 공공데이터에 없는 무장애 정보를 사진과 함께 제보한다. */
export async function submitReport(
  draft: ReportDraft,
  photos: File[],
): Promise<ReportReceipt> {
  validateApiBaseUrl();
  if (!apiBaseUrl) {
    // 로컬 미리보기에서는 서버 없이 접수 화면만 확인한다.
    await new Promise((resolve) => window.setTimeout(resolve, 400));
    const stamp = new Date().toISOString().slice(2, 10).replace(/-/g, "");
    return {
      receiptNo: `CR-${stamp}-DEMO01`,
      status: "pending",
      photosSubmitted: photos.length,
      photosStored: 0,
    };
  }

  const form = new FormData();
  form.set("placeName", draft.placeName.trim());
  form.set("address", draft.address.trim());
  form.set("needs", draft.needs.join(","));
  form.set("facilities", draft.facilities.join(","));
  form.set("note", draft.note.trim());
  photos.slice(0, REPORT_PHOTO_LIMIT).forEach((photo) => {
    form.append("photos", photo, photo.name);
  });

  const controller = new AbortController();
  const timeout = window.setTimeout(() => controller.abort(), 45000);
  try {
    const response = await fetch(`${apiBaseUrl}/api/v1/reports`, {
      method: "POST",
      body: form,
      headers: { Accept: "application/json" },
      signal: controller.signal,
    });
    const payload = await response.json().catch(() => null);
    if (!response.ok) {
      const detail =
        payload && typeof payload.detail === "string"
          ? payload.detail
          : "지금은 제보를 보낼 수 없어요. 잠시 후 다시 시도해 주세요.";
      throw new Error(detail);
    }
    if (!payload?.data?.receiptNo) {
      throw new Error("접수 결과를 확인하지 못했어요.");
    }
    countUsage("report");
    return payload.data as ReportReceipt;
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") {
      throw new Error(
        "제보 전송이 늦어지고 있어요. 잠시 후 다시 시도해 주세요.",
      );
    }
    throw error;
  } finally {
    window.clearTimeout(timeout);
  }
}

/** 현장에서 직접 잰 값을 보낸다. 검수가 끝나야 다른 사람에게 보인다. */
export async function submitFieldCheck(
  draft: FieldCheckDraft,
  photos: File[],
  token?: string,
): Promise<FieldCheckReceipt> {
  validateApiBaseUrl();
  const itemCount = Object.keys(draft.measurements).length;
  if (!apiBaseUrl) {
    await new Promise((resolve) => window.setTimeout(resolve, 400));
    return { receiptNo: "CF-000000-DEMO01", itemCount, photosStored: 0 };
  }

  const form = new FormData();
  form.set("placeName", draft.placeName.trim());
  form.set("address", draft.address.trim());
  form.set("contentId", draft.contentId);
  form.set("contributor", draft.contributor);
  form.set("checkedOn", draft.checkedOn);
  form.set("measurements", JSON.stringify(draft.measurements));
  form.set("note", draft.note.trim());
  form.set("reporterKey", reporterKey());
  photos.slice(0, REPORT_PHOTO_LIMIT).forEach((photo) => {
    form.append("photos", photo, photo.name);
  });

  const send = (withToken: boolean) =>
    fetch(`${apiBaseUrl}/api/v1/field-checks`, {
      method: "POST",
      body: form,
      headers: {
        Accept: "application/json",
        ...(withToken && token ? { Authorization: `Bearer ${token}` } : {}),
      },
      signal: AbortSignal.timeout(45000),
    });
  try {
    let response = await send(true);
    // 연결이 만료됐어도 적은 값을 버리지 않고 로그인 없이 보낸다.
    if (response.status === 401 && token) response = await send(false);
    if (!response.ok) {
      throw await readError(
        response,
        "지금은 보낼 수 없어요. 잠시 후 다시 시도해 주세요.",
      );
    }
    const payload = await response.json();
    if (!payload?.data?.receiptNo) {
      throw new Error("접수 결과를 확인하지 못했어요.");
    }
    countUsage("field_check");
    return payload.data as FieldCheckReceipt;
  } catch (error) {
    if (error instanceof DOMException) {
      throw new Error("전송이 늦어지고 있어요. 잠시 후 다시 시도해 주세요.");
    }
    if (error instanceof TypeError) {
      throw new Error("서버에 연결하지 못했어요. 인터넷 연결을 확인해 주세요.");
    }
    throw error;
  }
}

/** 서버(backend/app/usage.py)와 같은 이름을 쓴다. */
export type UsageEvent =
  "visit" | "result" | "fit" | "save" | "share" | "report" | "field_check";

const counted = new Set<UsageEvent>();

/** 웹에서 어느 단계까지 왔는지 하루 합계에 더한다. 페이지를 한 번 열 때 단계마다 한 번만 센다.
 *  기기 번호, 검색어, 휠체어 치수는 보내지 않는다. 실패해도 화면에는 영향을 주지 않는다. */
export function countUsage(event: UsageEvent) {
  if (import.meta.env.VITE_TARGET !== "web" || !apiBaseUrl) return;
  if (counted.has(event)) return;
  counted.add(event);
  void fetch(`${apiBaseUrl}/api/v1/usage`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      event,
      from: readVisitSource(window.location.search),
    }),
    keepalive: true,
  }).catch(() => undefined);
}

async function readData<T>(path: string): Promise<T | null> {
  if (!apiBaseUrl) return null;
  try {
    const response = await fetch(`${apiBaseUrl}${path}`, {
      headers: { Accept: "application/json" },
      signal: AbortSignal.timeout(20000),
    });
    return response.ok ? ((await response.json()).data as T) : null;
  } catch {
    return null;
  }
}

/** 리워드 조건. 알 수 없으면 null이고, 그때는 리워드를 말하지 않는다. */
export const loadReportProgram = () =>
  readData<ReportProgram>("/api/v1/report-program");

export const loadFieldCheckStatus = (receiptNo: string) =>
  readData<FieldCheckStatus>(
    `/api/v1/field-checks/${encodeURIComponent(receiptNo)}`,
  );

/** 영어 찾기 화면의 목록. 휠체어 치수는 보내지 않고 화면에서 비교한다. */
export const loadPlaces = (city: string, category: string) =>
  readData<{ total: number; places: Place[] }>(
    `/api/v1/places?city=${encodeURIComponent(city)}&category=${encodeURIComponent(category)}`,
  );
