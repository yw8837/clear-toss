import {
  DETAIL_OPTIONS,
  NEEDS_OPTIONS,
  type DetailOption,
  type Need,
  type SavedRoute,
  type TripRequest,
} from "../types";
import { hasTossAccount } from "./platform";
import { EMPTY_FIT, FIT_RANGE, type FitProfile } from "./fit";
const PROFILE_KEY = "clearroute.profile.v1";
const SAVED_KEY = "clearroute.saved-routes.v1";
const SAVED_ACCOUNT_CACHE_KEY = "clearroute.saved-routes.account-cache.v1";
export interface LocalProfile {
  need: Need;
  region: string;
  origin: string;
  details: DetailOption[];
}
const DEFAULT_PROFILE: LocalProfile = {
  // 웹은 휠체어 이용자가 첫 대상이다.
  need: hasTossAccount ? "영유아" : "휠체어",
  region: "",
  origin: "",
  details: [],
};
function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null;
}
function isNeed(value: unknown): value is Need {
  return typeof value === "string" && NEEDS_OPTIONS.includes(value as Need);
}
function isDetail(value: unknown): value is DetailOption {
  return (
    typeof value === "string" && DETAIL_OPTIONS.includes(value as DetailOption)
  );
}
function readDetails(value: unknown): DetailOption[] {
  return Array.isArray(value) ? value.filter(isDetail).slice(0, 8) : [];
}
function isTripRequest(value: unknown): value is TripRequest {
  return (
    isRecord(value) &&
    typeof value.region === "string" &&
    value.region.length <= 80 &&
    isNeed(value.needs) &&
    (value.details === undefined || Array.isArray(value.details)) &&
    (value.origin === undefined ||
      (typeof value.origin === "string" && value.origin.length <= 120)) &&
    (value.date === undefined ||
      (typeof value.date === "string" && /^\d{8}$|^$/.test(value.date)))
  );
}
function isSavedRoute(value: unknown): value is SavedRoute {
  return (
    isRecord(value) &&
    typeof value.id === "string" &&
    value.id.length <= 100 &&
    typeof value.createdAt === "string" &&
    isTripRequest(value.request) &&
    isRecord(value.result) &&
    typeof value.result.지역 === "string" &&
    Array.isArray(value.result.추천_관광지) &&
    value.result.추천_관광지.length <= 20 &&
    value.result.추천_관광지.every(
      (place) =>
        isRecord(place) &&
        typeof place.이름 === "string" &&
        place.이름.length <= 200,
    )
  );
}
export function loadProfile(): LocalProfile {
  try {
    const value = window.localStorage.getItem(PROFILE_KEY);
    if (!value) return DEFAULT_PROFILE;
    const parsed: unknown = JSON.parse(value);
    return isRecord(parsed) &&
      isNeed(parsed.need) &&
      typeof parsed.region === "string" &&
      parsed.region.length <= 80
      ? {
          need: parsed.need,
          // 이전 목적지는 개인 설정으로 보관하지 않는다. 검색창은 항상 빈칸으로 시작한다.
          region: "",
          origin:
            typeof parsed.origin === "string" && parsed.origin.length <= 120
              ? parsed.origin
              : "",
          details: readDetails(parsed.details),
        }
      : DEFAULT_PROFILE;
  } catch {
    return DEFAULT_PROFILE;
  }
}
export function saveProfile(profile: LocalProfile) {
  try {
    if (!isNeed(profile.need) || typeof profile.region !== "string") return;
    window.localStorage.setItem(
      PROFILE_KEY,
      JSON.stringify({
        need: profile.need,
        // 마지막 검색어를 되살리지 않아 오입력·오해를 줄인다.
        region: "",
        origin: profile.origin.trim().slice(0, 120),
        details: readDetails(profile.details),
      }),
    );
  } catch {
    // 저장 공간을 사용할 수 없더라도 검색 기능은 계속 제공한다.
  }
}
export function loadSavedRoutes(): SavedRoute[] {
  try {
    const value = window.localStorage.getItem(SAVED_KEY);
    if (!value) return [];
    const parsed: unknown = JSON.parse(value);
    return Array.isArray(parsed)
      ? parsed.filter(isSavedRoute).slice(0, 20)
      : [];
  } catch {
    return [];
  }
}
export function savedRoutesAreAccountCache(): boolean {
  try {
    return window.localStorage.getItem(SAVED_ACCOUNT_CACHE_KEY) === "true";
  } catch {
    return false;
  }
}

export function saveSavedRoutes(routes: SavedRoute[], accountCache = false) {
  try {
    window.localStorage.setItem(
      SAVED_KEY,
      JSON.stringify(routes.filter(isSavedRoute).slice(0, 20)),
    );
    if (accountCache) {
      window.localStorage.setItem(SAVED_ACCOUNT_CACHE_KEY, "true");
    } else {
      window.localStorage.removeItem(SAVED_ACCOUNT_CACHE_KEY);
    }
  } catch {
    // 저장 실패는 화면의 검색 결과를 막지 않는다.
  }
}

const FIT_KEY = "clearroute.fit.v1";

function limited(value: unknown, min: number, max: number): number | null {
  return typeof value === "number" && value >= min && value <= max
    ? value
    : null;
}

/** 내 조건은 이 기기에만 둔다. 서버로 보내지 않는다. */
export function loadFitProfile(): FitProfile {
  try {
    const parsed: unknown = JSON.parse(
      window.localStorage.getItem(FIT_KEY) ?? "null",
    );
    if (!isRecord(parsed)) return EMPTY_FIT;
    return {
      widthCm: limited(parsed.widthCm, ...FIT_RANGE.widthCm),
      maxStepCm: limited(parsed.maxStepCm, ...FIT_RANGE.maxStepCm),
      seatHeightCm: limited(parsed.seatHeightCm, ...FIT_RANGE.seatHeightCm),
      needToilet: parsed.needToilet === true,
      needElevator: parsed.needElevator === true,
    };
  } catch {
    return EMPTY_FIT;
  }
}

export function saveFitProfile(profile: FitProfile) {
  try {
    window.localStorage.setItem(FIT_KEY, JSON.stringify(profile));
  } catch {
    // 저장하지 못해도 이번 화면에서는 그대로 비교할 수 있다.
  }
}

const SETTINGS_KEY = "clearroute.settings.v1";
export type MapProvider = "kakao" | "naver";

export interface AppSettings {
  mapProvider: MapProvider;
  weatherAlertsDefault: boolean;
  placeAlertsDefault: boolean;
}

const DEFAULT_SETTINGS: AppSettings = {
  mapProvider: "kakao",
  weatherAlertsDefault: true,
  placeAlertsDefault: true,
};

export function loadAppSettings(): AppSettings {
  try {
    const raw = window.localStorage.getItem(SETTINGS_KEY);
    if (!raw) return DEFAULT_SETTINGS;
    const parsed: unknown = JSON.parse(raw);
    if (!isRecord(parsed)) return DEFAULT_SETTINGS;
    return {
      mapProvider: parsed.mapProvider === "naver" ? "naver" : "kakao",
      weatherAlertsDefault: parsed.weatherAlertsDefault !== false,
      placeAlertsDefault: parsed.placeAlertsDefault !== false,
    };
  } catch {
    return DEFAULT_SETTINGS;
  }
}

export function saveAppSettings(settings: AppSettings) {
  try {
    window.localStorage.setItem(
      SETTINGS_KEY,
      JSON.stringify({
        mapProvider: settings.mapProvider === "naver" ? "naver" : "kakao",
        weatherAlertsDefault: Boolean(settings.weatherAlertsDefault),
        placeAlertsDefault: Boolean(settings.placeAlertsDefault),
      }),
    );
  } catch {
    // 설정 저장에 실패해도 기본 기능은 계속 동작한다.
  }
}

const REPORTER_KEY = "clearroute.reporter.v1";
const REPORTS_KEY = "clearroute.my-reports.v1";
export interface MyReport {
  receiptNo: string;
  placeName: string;
}

/** 같은 사람의 제보를 두 사람으로 세지 않으려고 기기에서 만드는 무작위 번호. */
export function reporterKey(): string {
  try {
    const saved = localStorage.getItem(REPORTER_KEY);
    if (saved) return saved;
    const made = crypto.randomUUID();
    localStorage.setItem(REPORTER_KEY, made);
    return made;
  } catch {
    return "";
  }
}

export function loadMyReports(): MyReport[] {
  try {
    const parsed: unknown = JSON.parse(
      localStorage.getItem(REPORTS_KEY) ?? "[]",
    );
    return Array.isArray(parsed)
      ? parsed
          .filter(
            (item): item is MyReport =>
              isRecord(item) &&
              typeof item.receiptNo === "string" &&
              typeof item.placeName === "string",
          )
          .slice(0, 20)
      : [];
  } catch {
    return [];
  }
}

export function addMyReport(report: MyReport): void {
  try {
    localStorage.setItem(
      REPORTS_KEY,
      JSON.stringify([report, ...loadMyReports()].slice(0, 20)),
    );
  } catch {
    // 저장이 막힌 기기에서도 접수 번호는 화면에 보인다.
  }
}
