import type {
  Coverage,
  RecommendationResponse,
  ReportDraft,
  ReportReceipt,
  TripRequest,
  TripResult,
} from "../types";

const rawApiBaseUrl = (import.meta.env.VITE_API_BASE_URL ?? "").trim();
const apiBaseUrl = rawApiBaseUrl.replace(/\/$/, "");
const demoAllowed =
  import.meta.env.DEV || import.meta.env.VITE_ALLOW_DEMO === "true";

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
      허브_km: 0.6,
      허브_분: 4,
    },
    {
      이름: "국립중앙박물관",
      주소: "서울특별시 용산구 서빙고로 137",
      안심포인트: ["휠체어 접근", "장애인 주차", "장애인 화장실"],
      검증항목수: 3,
      검증: "공공데이터 예시",
      허브_km: 4.3,
      허브_분: 15,
    },
    {
      이름: "용산가족공원",
      주소: "서울특별시 용산구 서빙고로 185",
      안심포인트: ["무장애 동선", "휴식 공간", "장애인 화장실"],
      검증항목수: 3,
      검증: "공공데이터 예시",
      허브_km: 4.8,
      허브_분: 18,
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
export async function searchReportLocations(query: string): Promise<ReportLocation[]> {
  validateApiBaseUrl();
  const cleanQuery = query.trim();
  if (cleanQuery.length < 2) {
    throw new Error("장소명 또는 주소를 두 글자 이상 입력해 주세요.");
  }
  if (!apiBaseUrl) {
    throw new Error("지도 검색은 운영 앱에서 사용할 수 있어요.");
  }

  const controller = new AbortController();
  const timeout = window.setTimeout(() => controller.abort(), 9000);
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
      throw new Error("지도 검색 응답이 늦어지고 있어요. 잠시 후 다시 시도해 주세요.");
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
    const stamp = new Date()
      .toISOString()
      .slice(2, 10)
      .replace(/-/g, "");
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
    return payload.data as ReportReceipt;
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") {
      throw new Error("제보 전송이 늦어지고 있어요. 잠시 후 다시 시도해 주세요.");
    }
    throw error;
  } finally {
    window.clearTimeout(timeout);
  }
}
