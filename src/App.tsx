import { useEffect, useMemo, useRef, useState } from "react";
import { useDialog } from "@toss/tds-mobile";
import {
  countUsage,
  createSavedTrip,
  deleteSavedTrip,
  disconnectAuthSession,
  exchangeTossLogin,
  fetchSavedTrips,
  getAuthStatus,
  recommendTrip,
  searchReportLocations,
  updateSavedTripAlerts,
  verifyAuthSession,
  type ReportLocation,
} from "./lib/api";
import { sortByDetails, spacePlaceName } from "./lib/detail";
import {
  checkFit,
  EMPTY_FIT,
  fitRank,
  hasFitProfile,
  type FitProfile,
} from "./lib/fit";
import {
  readMeasureLink,
  readSharedTrip,
  resolveEntryPath,
  sharedTripPath,
} from "./lib/entry";
import {
  APP_NAME,
  hasTossAccount,
  openExternal,
  readInitialSchemeUrl,
  requestAlertAgreement,
  shareText,
  startTossLogin,
} from "./lib/platform";
import { ensureUserKey } from "./lib/user-key";
import {
  clearAuthSession,
  loadAuthSession,
  readMapOpenCount,
  recordMapOpen,
  saveAuthSession,
  type AuthSession,
} from "./lib/auth";
import {
  loadAppSettings,
  loadFitProfile,
  loadProfile,
  loadSavedRoutes,
  saveAppSettings,
  saveFitProfile,
  saveProfile,
  saveSavedRoutes,
  savedRoutesAreAccountCache,
  type AppSettings,
} from "./lib/storage";
import CoverageNotice from "./components/CoverageNotice";
import WebHome from "./components/WebHome";
import DataInfo from "./components/DataInfo";
import DataSources from "./components/DataSources";
import ReportSheet from "./components/ReportSheet";
import FieldCheckSheet from "./components/FieldCheckSheet";
import FitProfileEditor from "./components/FitProfileEditor";
import { moveRadio } from "./lib/a11y";
import { FitPanel, PlaceEvidence } from "./components/PlaceEvidence";
import AppBannerAd from "./components/AppBannerAd";
import {
  DETAIL_OPTIONS,
  DETAIL_SUGGESTION,
  NEED_LABEL,
  NEEDS_OPTIONS,
  type Coverage,
  type DetailOption,
  type Need,
  type Place,
  type RecommendationResponse,
  type SavedRoute,
  type TripRequest,
} from "./types";
import "./App.css";

type Tab = "home" | "check" | "about" | "profile";
type Trust = "difficult" | "verified" | "partial" | "unknown";

const initial = loadProfile();
const initialAuth = loadAuthSession();
const initialSaved = (() => {
  if (!initialAuth && savedRoutesAreAccountCache()) {
    saveSavedRoutes([]);
    return [];
  }
  return loadSavedRoutes();
})();
const initialSettings = loadAppSettings();
const initialFit = loadFitProfile();
const alertAgreementTemplate = (
  import.meta.env.VITE_TOSS_NOTIFICATION_TEMPLATE_CODE ?? ""
).trim();

const NEED_ORDER: readonly Need[] = hasTossAccount
  ? NEEDS_OPTIONS
  : ["휠체어", "고령", "영유아", "임산부"];
const needSummary: Record<Need, string> = {
  영유아: "유모차와 함께 가요",
  임산부: "임신 중이에요",
  휠체어: "휠체어로 이동해요",
  고령: "어르신과 함께 가요",
};

function todayString() {
  const now = new Date();
  const offset = now.getTimezoneOffset() * 60000;
  return new Date(now.getTime() - offset).toISOString().slice(0, 10);
}

function trustOf(
  points?: string[],
  verifiedCount?: number,
  destinationState?: string,
  cautions?: string[],
): Trust {
  if (destinationState === "difficult") return "difficult";
  // 이용이 어려운 항목이 함께 적힌 곳을 '확인됨'으로만 보여주지 않는다.
  if (cautions?.length) return points?.length ? "partial" : "difficult";
  // 입력한 목적지를 공공데이터에서 그대로 찾아낸 경우는 확인된 것으로 본다.
  if (destinationState === "verified") return "verified";
  const count = verifiedCount ?? points?.length ?? 0;
  if (!count) return "unknown";
  return count >= 3 ? "verified" : "partial";
}

function TrustBadge({ state, count }: { state: Trust; count?: number }) {
  const label =
    state === "difficult"
      ? "이용 어려움"
      : state === "verified"
        ? `확인됨${count ? ` · ${count}개 항목` : ""}`
        : state === "partial"
          ? "일부 확인"
          : "정보 없음";
  const symbol = { difficult: "×", verified: "✓", partial: "!", unknown: "?" }[
    state
  ];
  return (
    <span className={`trust ${state}`}>
      <b aria-hidden="true">{symbol}</b>
      {label}
    </span>
  );
}

export default function App() {
  const { openConfirm } = useDialog();
  const [tab, setTab] = useState<Tab>("home");
  const [bannerVisible, setBannerVisible] = useState(false);
  const [inputFocused, setInputFocused] = useState(false);
  const [reportOpen, setReportOpen] = useState(false);
  const [checkPlace, setCheckPlace] = useState<Place | null>(null);
  const [checkedByFacility, setCheckedByFacility] = useState(false);
  const [fit, setFit] = useState<FitProfile>(initialFit);
  const [fitOpen, setFitOpen] = useState(
    !hasTossAccount && initial.need === "휠체어" && !hasFitProfile(initialFit),
  );
  const [detailOpen, setDetailOpen] = useState(initial.details.length > 0);
  const [request, setRequest] = useState<TripRequest>({
    region: initial.region,
    needs: initial.need,
    details: initial.details,
    origin: initial.origin,
    date: todayString(),
  });
  const [response, setResponse] = useState<RecommendationResponse | null>(null);
  const [searchedQuery, setSearchedQuery] = useState("");
  const [saved, setSaved] = useState<SavedRoute[]>(initialSaved);
  const [authSession, setAuthSession] = useState<AuthSession | null>(
    initialAuth,
  );
  const [settings, setSettings] = useState<AppSettings>(initialSettings);
  const [connecting, setConnecting] = useState(false);
  const [saving, setSaving] = useState(false);
  const [loading, setLoading] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  const shownTab = useRef<Tab>("home");
  const regionInputRef = useRef<HTMLInputElement>(null);
  const [placeResults, setPlaceResults] = useState<ReportLocation[]>([]);
  const [placeLoading, setPlaceLoading] = useState(false);
  const [placeNotice, setPlaceNotice] = useState("");
  // 저장한 여행을 열면 검색 폼 없이 그 여행지 정보만 보여 준다.
  const [savedView, setSavedView] = useState(false);

  const trip = response?.data;
  const coverage: Coverage = response?.meta.coverage ?? "ok";
  const details = useMemo(() => request.details ?? [], [request.details]);
  // 결과에 실제로 반영된 검색어 기준으로 목적지를 맨 위에 고정한다.
  const searchedRegion = trip?.지역 ?? "";
  // 사용자가 입력한 검색어를 그대로 헤더에 쓴다(예: "해운대해수욕장" → "해운대 해수욕장").
  const displayPlace = spacePlaceName(searchedQuery) || searchedRegion;
  const rows = useMemo(
    () =>
      sortByDetails(
        trip?.추천_관광지 ?? [],
        details,
        searchedQuery || searchedRegion,
        hasFitProfile(fit)
          ? (place) => fitRank(checkFit(place, fit).state)
          : undefined,
      ),
    [trip, details, searchedQuery, searchedRegion, fit],
  );
  const places = rows.map((row) => row.place);
  const matchedCount = rows.filter((row) => row.matched.length > 0).length;

  const isSaved = useMemo(
    () =>
      !!trip &&
      saved.some(
        (item) =>
          item.result.지역 === trip.지역 &&
          item.request.needs === request.needs &&
          (item.request.date ?? "") === (request.date ?? ""),
      ),
    [trip, saved, request.needs, request.date],
  );

  /** 조건은 하나만 고른다. 조건을 바꾸면 세부 항목도 그 조건에 맞게 정리한다. */
  function chooseNeed(need: Need) {
    const nextDetails = (request.details ?? []).filter((item) =>
      DETAIL_SUGGESTION[need].includes(item),
    );
    setRequest((prev) => ({ ...prev, needs: need, details: nextDetails }));
    // 목적지는 기억하지 않지만, 사용자가 고른 기본 조건은 이 기기에 저장한다.
    saveProfile({
      region: "",
      origin: request.origin ?? "",
      need,
      details: nextDetails,
    });
  }

  function toggleDetail(option: DetailOption) {
    setRequest((prev) => {
      const current = prev.details ?? [];
      return {
        ...prev,
        details: current.includes(option)
          ? current.filter((item) => item !== option)
          : [...current, option],
      };
    });
  }

  function changeDefaultOrigin(origin: string) {
    setRequest((prev) => ({ ...prev, origin }));
    saveProfile({
      region: "",
      origin,
      need: request.needs,
      details,
    });
  }

  function changeFit(next: FitProfile) {
    setFit(next);
    saveFitProfile(next);
    countUsage("fit");
  }

  async function findPlace() {
    const query = request.region.trim();
    if (query.length < 2) {
      setPlaceNotice("가실 곳을 두 글자 이상 적어 주세요.");
      setPlaceResults([]);
      regionInputRef.current?.focus();
      return;
    }

    setPlaceLoading(true);
    setPlaceNotice("");
    try {
      const found = await searchReportLocations(query);
      setPlaceResults(found);
      if (!found.length) {
        setPlaceNotice(
          "찾은 결과가 없어요. 적은 그대로 바로 알아볼 수도 있어요.",
        );
      }
    } catch {
      setPlaceNotice(
        "지금은 장소를 찾지 못했어요. 적은 그대로 알아보기를 눌러 주세요.",
      );
      setPlaceResults([]);
    } finally {
      setPlaceLoading(false);
    }
  }

  function choosePlace(place: ReportLocation) {
    setRequest((prev) => ({ ...prev, region: place.name }));
    setPlaceResults([]);
    setPlaceNotice("");
  }

  async function search(event: React.FormEvent) {
    event.preventDefault();
    await runSearch(request);
  }

  async function runSearch(next: TripRequest) {
    const region = next.region.trim();
    if (!region) {
      setError("어디에 가시는지 입력해 주세요.");
      regionInputRef.current?.focus();
      return;
    }

    setLoading(true);
    setError("");
    setMessage("");
    saveProfile({
      region: "",
      origin: next.origin ?? "",
      need: next.needs,
      details,
    });
    try {
      setSearchedQuery(region);
      setResponse(await recommendTrip({ ...next, region }));
      countUsage("result");
    } catch (e) {
      setError(
        e instanceof Error
          ? e.message
          : "지금은 정보를 확인할 수 없어요. 잠시 후 다시 시도해 주세요.",
      );
    } finally {
      setLoading(false);
    }
  }

  async function connectTossAccount(
    reason: "save" | "map" | "profile" = "profile",
  ): Promise<AuthSession | null> {
    if (authSession) return authSession;
    if (connecting) return null;

    const copy = {
      save: {
        title: "여행을 저장할까요?",
        description:
          "토스 계정을 연결하면 저장한 여행을 다시 보고, 날씨와 접근성 정보가 바뀔 때 알림도 받을 수 있어요.",
      },
      map: {
        title: "지도를 계속 볼까요?",
        description:
          "토스 계정을 연결하면 지도 보기를 계속 이용하고, 자주 찾는 여행지도 저장할 수 있어요.",
      },
      profile: {
        title: "토스 계정을 연결할까요?",
        description: "저장한 여행과 알림 설정을 이 계정에서 관리할 수 있어요.",
      },
    }[reason];
    const confirmed = await openConfirm({
      title: copy.title,
      description: copy.description,
      confirmButton: "연결하기",
      cancelButton: "다음에",
    });
    if (!confirmed) return null;

    setConnecting(true);
    setError("");
    try {
      const status = await getAuthStatus();
      if (!status.loginEnabled) {
        throw new Error(
          "토스 계정 연결을 준비하고 있어요. 설정이 끝나면 사용할 수 있어요.",
        );
      }
      const login = await startTossLogin();
      const connected = await exchangeTossLogin(
        login.authorizationCode,
        login.referrer,
      );
      const session: AuthSession = {
        token: connected.sessionToken,
        expiresAt: connected.expiresAt,
      };
      saveAuthSession(session);
      setAuthSession(session);

      // 이전 버전에서 이 기기에 저장한 여행은 첫 연결 때 서버로 옮긴다.
      // 개별 항목 이관 실패가 계정 연결 자체를 취소하지 않게 분리한다.
      try {
        const remote = await fetchSavedTrips(session.token);
        const remoteIds = new Set(remote.map((item) => item.id));
        const legacy = loadSavedRoutes().filter(
          (item) => !remoteIds.has(item.id),
        );
        let skipped = 0;
        for (const item of legacy.slice(0, Math.max(0, 20 - remote.length))) {
          try {
            await createSavedTrip(
              session.token,
              item,
              item.alerts ?? { weather: false, place: false, agreed: false },
            );
          } catch {
            skipped += 1;
          }
        }
        const merged = await fetchSavedTrips(session.token);
        setSaved(merged);
        saveSavedRoutes(merged, true);
        setMessage(
          skipped
            ? `토스 계정에 연결했어요. 이전 저장 ${skipped}개는 다시 확인해 주세요.`
            : "토스 계정에 연결했어요. 저장한 여행도 그대로 옮겼어요.",
        );
      } catch {
        setMessage(
          "토스 계정에 연결했어요. 저장 목록은 잠시 후 다시 불러올게요.",
        );
      }
      return session;
    } catch (cause) {
      const text =
        cause instanceof Error
          ? cause.message
          : "토스 계정을 연결하지 못했어요. 다시 시도해 주세요.";
      setError(text);
      return null;
    } finally {
      setConnecting(false);
    }
  }

  async function saveRoute() {
    if (!trip || isSaved || saving) return;
    const item: SavedRoute = {
      id: crypto.randomUUID(),
      createdAt: new Date().toISOString(),
      request,
      result: trip,
      alerts: { weather: false, place: false, agreed: false },
    };
    if (!hasTossAccount) {
      const next = [item, ...saved].slice(0, 20);
      setSaved(next);
      saveSavedRoutes(next);
      countUsage("save");
      setMessage("이 기기에 저장했어요. 내 정보에서 다시 볼 수 있어요.");
      return;
    }
    const session = authSession ?? (await connectTossAccount("save"));
    if (!session) return;

    setSaving(true);
    setError("");
    try {
      const stored = await createSavedTrip(
        session.token,
        item,
        item.alerts ?? { weather: false, place: false, agreed: false },
      );
      const next = [
        stored,
        ...saved.filter((row) => row.id !== stored.id),
      ].slice(0, 20);
      setSaved(next);
      saveSavedRoutes(next, true);
      setMessage("저장했어요. 내 정보에서 다시 볼 수 있어요.");

      const defaultAlerts = {
        weather: settings.weatherAlertsDefault,
        place: settings.placeAlertsDefault,
        agreed: false,
      };
      const wantsAlerts =
        (defaultAlerts.weather || defaultAlerts.place) &&
        (await openConfirm({
          title: "변경되면 알려드릴까요?",
          description:
            "방문일 날씨나 경사로·엘리베이터 같은 접근성 정보가 달라지면 토스 알림으로 알려드려요.",
          confirmButton: "알림 받기",
          cancelButton: "지금은 안 받기",
        }));
      if (wantsAlerts) {
        const status = await getAuthStatus();
        if (!status.messagingEnabled || !alertAgreementTemplate) {
          setMessage(
            "여행은 저장했어요. 알림 기능은 콘솔 설정이 끝난 뒤 켤 수 있어요.",
          );
          return;
        }
        const agreement = await requestAlertAgreement(alertAgreementTemplate);
        if (agreement === "rejected") {
          setMessage("여행은 저장했어요. 알림은 신청하지 않았어요.");
          return;
        }
        const updated = await updateSavedTripAlerts(session.token, stored.id, {
          ...defaultAlerts,
          agreed: true,
        });
        const withAlerts = next.map((row) =>
          row.id === updated.id ? updated : row,
        );
        setSaved(withAlerts);
        saveSavedRoutes(withAlerts, true);
        setMessage("저장했어요. 날씨나 접근성 정보가 달라지면 알려드릴게요.");
      }
    } catch (cause) {
      setError(
        cause instanceof Error
          ? cause.message
          : "여행을 저장하지 못했어요. 잠시 후 다시 시도해 주세요.",
      );
    } finally {
      setSaving(false);
    }
  }

  /** 토스 버전은 연결 전 지도 보기를 두 번까지 허용한다. 웹 버전은 제한이 없다. */
  async function canOpenMap(): Promise<boolean> {
    if (!hasTossAccount || authSession) return true;
    if (readMapOpenCount() >= 2) {
      return (await connectTossAccount("map")) !== null;
    }
    recordMapOpen();
    return true;
  }

  async function openPlaceMap(place: (typeof places)[number]) {
    const x = place.좌표?.x;
    const y = place.좌표?.y;
    if (!x || !y) return;

    if (!(await canOpenMap())) return;
    const mapUrl =
      settings.mapProvider === "naver"
        ? `https://map.naver.com/p/search/${encodeURIComponent(`${place.이름} ${place.주소 ?? ""}`.trim())}`
        : `https://map.kakao.com/link/map/${encodeURIComponent(place.이름)},${y},${x}`;
    await openExternal(mapUrl);
  }

  async function openNearbyStaysMap(region: string) {
    const keyword = `${region} 숙소`.trim();
    if (!region) return;

    if (!(await canOpenMap())) return;
    const mapUrl =
      settings.mapProvider === "naver"
        ? `https://map.naver.com/p/search/${encodeURIComponent(keyword)}`
        : `https://map.kakao.com/link/search/${encodeURIComponent(keyword)}`;
    await openExternal(mapUrl);
  }

  async function openRegionMap(region: string) {
    const keyword = region.trim();
    if (!keyword) return;

    if (!(await canOpenMap())) return;
    const mapUrl =
      settings.mapProvider === "naver"
        ? `https://map.naver.com/p/search/${encodeURIComponent(keyword)}`
        : `https://map.kakao.com/link/search/${encodeURIComponent(keyword)}`;
    await openExternal(mapUrl);
  }

  function changeAppSettings(next: AppSettings) {
    setSettings(next);
    saveAppSettings(next);
    setMessage("앱 설정을 저장했어요.");
  }

  async function disconnectTossAccount() {
    if (!authSession) return;
    const confirmed = await openConfirm({
      title: "이 기기에서 연결을 해제할까요?",
      description:
        "서버에 저장된 여행은 지워지지 않으며, 다음에 다시 연결하면 불러올 수 있어요.",
      confirmButton: "연결 해제",
      cancelButton: "취소",
    });
    if (!confirmed) return;
    try {
      await disconnectAuthSession(authSession.token);
    } catch {
      // 서버 세션 폐기에 실패해도 이 기기에서는 원문 토큰을 즉시 지운다.
    }
    clearAuthSession();
    setAuthSession(null);
    setSaved([]);
    saveSavedRoutes([]);
    setMessage("이 기기에서 토스 계정 연결을 해제했어요.");
  }

  async function changeSavedAlerts(id: string, kind: "weather" | "place") {
    if (!authSession) return;
    const target = saved.find((item) => item.id === id);
    if (!target) return;
    const current = target.alerts ?? {
      weather: false,
      place: false,
      agreed: false,
    };
    const next = { ...current, [kind]: !current[kind] };

    try {
      if (next[kind] && !current.agreed) {
        const status = await getAuthStatus();
        if (!status.messagingEnabled || !alertAgreementTemplate) {
          throw new Error(
            "알림 기능은 앱인토스 콘솔 설정이 끝난 뒤 켤 수 있어요.",
          );
        }
        const agreement = await requestAlertAgreement(alertAgreementTemplate);
        if (agreement === "rejected") {
          setMessage("알림은 신청하지 않았어요.");
          return;
        }
        next.agreed = true;
      }
      const updated = await updateSavedTripAlerts(authSession.token, id, next);
      const items = saved.map((item) => (item.id === id ? updated : item));
      setSaved(items);
      saveSavedRoutes(items, true);
      setMessage(next[kind] ? "알림을 켰어요." : "알림을 껐어요.");
    } catch (cause) {
      setError(
        cause instanceof Error ? cause.message : "알림 설정을 바꾸지 못했어요.",
      );
    }
  }

  async function shareRoute() {
    if (!trip) return;
    try {
      const lines = places.length
        ? places.map((place, index) => `${index + 1}. ${place.이름}`).join("\n")
        : "확인된 장소가 아직 없어요.";
      await shareText(
        `${trip.지역} 방문 전 확인`,
        `${trip.지역} · ${NEED_LABEL[request.needs]}\n${lines}`,
        sharedTripPath(searchedQuery || trip.지역, request.needs),
      );
      countUsage("share");
      setMessage("확인한 정보를 공유했어요.");
    } catch {
      setMessage("이 기기에서는 공유를 완료할 수 없어요.");
    }
  }

  async function removeSaved(id: string) {
    const target = saved.find((item) => item.id === id);
    if (!target) return;
    const label = target.result.지역 || target.request.region || "저장한 여행";
    // 사용자 확인은 브라우저 기본 창 대신 TDS 모달로 받는다.
    const confirmed = await openConfirm({
      title: `${label} 정보를 지울까요?`,
      description: "지우면 저장 목록에서 바로 없어져요.",
      confirmButton: "지우기",
      cancelButton: "닫기",
    });
    if (!confirmed) return;

    try {
      if (authSession) {
        await deleteSavedTrip(authSession.token, id);
      }
      const next = saved.filter((item) => item.id !== id);
      setSaved(next);
      saveSavedRoutes(next, authSession !== null);
      setMessage("저장한 여행을 지웠어요.");
    } catch (cause) {
      setError(
        cause instanceof Error
          ? cause.message
          : "저장한 여행을 지우지 못했어요.",
      );
    }
  }

  function chooseSaved(item: SavedRoute) {
    setSavedView(true);
    setRequest(item.request);
    setResponse({
      data: item.result,
      meta: {
        mode: "demo",
        source: "저장한 정보",
        updatedAt: item.createdAt,
        coverage: item.result.추천_관광지?.length ? "ok" : "empty",
        placeCount: item.result.추천_관광지?.length ?? 0,
      },
    });
    setTab("check");
  }

  function startCheck() {
    setSavedView(false);
    setTab("check");
    window.requestAnimationFrame(() => regionInputRef.current?.focus());
  }

  useEffect(() => {
    if (!authSession) return;
    let alive = true;

    void (async () => {
      try {
        const valid = await verifyAuthSession(authSession.token);
        if (!alive) return;
        if (!valid) {
          clearAuthSession();
          setAuthSession(null);
          setSaved([]);
          saveSavedRoutes([]);
          return;
        }
        const remote = await fetchSavedTrips(authSession.token);
        if (!alive) return;
        setSaved(remote);
        saveSavedRoutes(remote, true);
      } catch {
        // 일시적 네트워크 오류라면 세션을 지우지 않고 다음 진입에서 다시 확인한다.
      }
    })();

    return () => {
      alive = false;
    };
  }, [authSession]);

  useEffect(() => {
    if (!message) return;
    const timer = window.setTimeout(() => setMessage(""), 4000);
    return () => window.clearTimeout(timer);
  }, [message]);

  // 앱을 여는 순간 사용자 식별키를 확보하고, 진입 경로에 맞는 화면을 열어 준다.
  useEffect(() => {
    let alive = true;

    void ensureUserKey();

    void (async () => {
      const schemeUrl = await readInitialSchemeUrl();
      if (!alive) return;
      const entry = resolveEntryPath(schemeUrl);
      if (entry === null) return;

      if (entry === "check") {
        setSavedView(false);
        setTab("check");
        return;
      }
      if (entry === "report") {
        setTab("home");
        setReportOpen(true);
        return;
      }
      setTab("about");
    })();

    return () => {
      alive = false;
    };
  }, []);

  useEffect(() => countUsage("visit"), []);

  // 웹은 조건을 적는 칸이 길어서, 결과가 나오면 그 자리로 내려 준다.
  useEffect(() => {
    if (!response || loading) return;
    const results = document.getElementById("trip-results");
    // 찾는 동안 단추가 꺼지면서 잃은 자리를 결과 앞으로 옮긴다.
    if (document.activeElement === document.body)
      results?.focus({ preventScroll: true });
    if (!hasTossAccount) results?.scrollIntoView();
  }, [response, loading]);

  // 누른 단추가 화면과 함께 사라지면 새 화면의 제목에서 이어 읽게 한다.
  useEffect(() => {
    if (tab === shownTab.current) return;
    shownTab.current = tab;
    if (document.activeElement !== document.body) return;
    const heading = document.querySelector<HTMLElement>("main h1");
    heading?.setAttribute("tabindex", "-1");
    heading?.focus({ preventScroll: true });
  }, [tab]);

  // 공유 링크로 들어온 사람에게 같은 조건의 결과를 바로 보여 준다.
  useEffect(() => {
    if (hasTossAccount) return;
    const measure = readMeasureLink(window.location.search);
    if (measure) {
      setCheckedByFacility(measure.byFacility);
      setCheckPlace(measure.place);
      return;
    }
    const shared = readSharedTrip(window.location.search);
    if (!shared) return;
    const next = { ...request, ...shared, details: [] };
    setRequest(next);
    setTab("check");
    void runSearch(next);
    // 처음 열 때 한 번만 실행한다. 이후 조건을 바꿔도 링크의 조건으로 되돌리지 않는다.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  function openTab(nextTab: Tab) {
    setTab(nextTab);
    document
      .querySelector<HTMLElement>(".app-page-content")
      ?.scrollTo({ top: 0, left: 0, behavior: "auto" });
  }

  const sheetOpen = reportOpen || checkPlace !== null;
  const appClassName = [
    "cr-app",
    bannerVisible && !sheetOpen && !inputFocused ? "has-banner-ad" : "",
    inputFocused ? "is-input-focused" : "",
    sheetOpen ? "is-modal-open" : "",
  ]
    .filter(Boolean)
    .join(" ");

  return (
    <main
      className={appClassName}
      onFocusCapture={(event) => {
        const target = event.target;
        if (
          target instanceof HTMLInputElement ||
          target instanceof HTMLTextAreaElement
        ) {
          setInputFocused(true);
        }
      }}
      onBlurCapture={(event) => {
        const nextTarget = event.relatedTarget;
        if (
          !(nextTarget instanceof HTMLInputElement) &&
          !(nextTarget instanceof HTMLTextAreaElement)
        ) {
          setInputFocused(false);
        }
      }}
    >
      <nav className="top-nav" aria-label="주요 메뉴">
        {(
          [
            ["home", "홈"],
            ["check", hasTossAccount ? "알아보기" : "찾기"],
            ["about", hasTossAccount ? "앱 정보" : "자료 출처"],
            ["profile", "내 정보"],
          ] as const
        ).map(([id, label]) => (
          <button
            key={id}
            type="button"
            className={tab === id ? "active" : ""}
            aria-current={tab === id ? "page" : undefined}
            onClick={() => openTab(id)}
          >
            {label}
          </button>
        ))}
      </nav>

      <div className="app-page-content">
        {tab === "home" && !hasTossAccount && (
          <WebHome onFind={startCheck} onReport={() => setReportOpen(true)} />
        )}

        {tab === "home" && hasTossAccount && (
          <>
            <section className="intro">
              <p className="kicker">장벽 없는 여행 도우미</p>
              <h1>
                내가 갈 여행지,
                <br />
                <em>얼마나 편한지</em> 미리 알아봐요.
              </h1>
              <p>
                휠체어를 타거나 유모차를 끌거나, 어르신과 함께 다니는 분들을
                위해 만들었어요.
              </p>
              <button type="button" className="main-cta" onClick={startCheck}>
                가기 전에 알아보기 <span aria-hidden="true">→</span>
              </button>
            </section>

            <section className="feature-grid" aria-label="확인할 수 있는 정보">
              <article>
                <h2>얼마나 편한지</h2>
                <p>경사로가 있는지, 엘리베이터는 어디인지 하나씩 알려줘요.</p>
              </article>
              <article>
                <h2>어떻게 갈지</h2>
                <p>그 동네 장애인콜택시 번호와 가까운 역을 알려줘요.</p>
              </article>
              <article>
                <h2>그날 날씨는</h2>
                <p>
                  비 오는 날은 다니기 훨씬 힘들어요. 가는 날 날씨를 미리 봐요.
                </p>
              </article>
              <article>
                <h2>같이 채워요</h2>
                <p>정보가 없거나 실제와 다르면 사진 찍어 보내주세요.</p>
              </article>
            </section>

            <section
              className="principle-strip"
              aria-label={`${APP_NAME} 정보 안내`}
            >
              <span aria-hidden="true">✓</span>
              <p>
                <b>확인된 정보만 먼저 보여드려요.</b>
                <br />
                모르는 정보는 모른다고 알려드려요.
              </p>
            </section>
          </>
        )}

        {tab === "check" && savedView && trip && (
          <section className="saved-view-bar">
            <p>저장해 둔 정보를 보고 있어요.</p>
            <button
              type="button"
              className="outline-button"
              onClick={startCheck}
            >
              다른 곳 알아보기
            </button>
          </section>
        )}

        {tab === "check" && !(savedView && trip) && (
          <>
            <section className="search-panel" aria-labelledby="search-heading">
              <h1 id="search-heading">어디 가시나요?</h1>
              <form onSubmit={search}>
                <label className="field" htmlFor="region-input">
                  가실 곳
                </label>
                <div className="location-search-row region-search-row">
                  <input
                    id="region-input"
                    ref={regionInputRef}
                    value={request.region}
                    onChange={(event) => {
                      setRequest({ ...request, region: event.target.value });
                      setPlaceResults([]);
                      setPlaceNotice("");
                    }}
                    placeholder="예: 강릉, 해운대, 국립중앙박물관"
                    maxLength={80}
                  />
                  <button
                    type="button"
                    className="location-search-button"
                    onClick={() => void findPlace()}
                    disabled={placeLoading}
                  >
                    {placeLoading ? "찾는 중" : "찾기"}
                  </button>
                </div>
                <p className="field-help">
                  장소 이름을 적고 찾기를 누르면 정확한 곳을 고를 수 있어요.
                </p>
                {placeNotice && (
                  <p className="location-error" role="alert">
                    {placeNotice}
                  </p>
                )}
                {placeResults.length > 0 && (
                  <ul
                    className="location-results"
                    aria-label="가실 곳 검색 결과"
                  >
                    {placeResults.map((place) => (
                      <li key={`${place.name}-${place.x}-${place.y}`}>
                        <button
                          type="button"
                          onClick={() => choosePlace(place)}
                        >
                          <b>{place.name}</b>
                          <span>{place.address}</span>
                        </button>
                      </li>
                    ))}
                  </ul>
                )}
                <div className="row-fields">
                  <label className="field">
                    가는 날짜
                    <input
                      type="date"
                      min={todayString()}
                      value={request.date ?? ""}
                      onChange={(event) =>
                        setRequest({ ...request, date: event.target.value })
                      }
                    />
                  </label>
                  <label className="field">
                    출발 장소 (선택)
                    <input
                      value={request.origin ?? ""}
                      onChange={(event) =>
                        setRequest({ ...request, origin: event.target.value })
                      }
                      placeholder="예: 서울역, 강남구"
                      maxLength={120}
                    />
                  </label>
                </div>

                <fieldset className="filter-block">
                  <legend>누구와 가시나요?</legend>
                  <div
                    className="chip-row"
                    role="radiogroup"
                    aria-label="여행 조건"
                    onKeyDown={moveRadio}
                  >
                    {NEED_ORDER.map((need) => (
                      <button
                        key={need}
                        type="button"
                        role="radio"
                        aria-checked={request.needs === need}
                        className={
                          request.needs === need ? "chip chosen" : "chip"
                        }
                        onClick={() => chooseNeed(need)}
                      >
                        {NEED_LABEL[need]}
                      </button>
                    ))}
                  </div>
                  <p className="filter-hint">{needSummary[request.needs]}</p>
                </fieldset>

                <fieldset className="filter-block">
                  <legend className="filter-legend-row">
                    <span>꼭 필요한 시설</span>
                    <button
                      type="button"
                      className="text-link inline"
                      onClick={() => setDetailOpen((open) => !open)}
                      aria-expanded={detailOpen}
                    >
                      {detailOpen ? "접기" : "직접 고르기"}
                    </button>
                  </legend>
                  {detailOpen ? (
                    <>
                      <div className="chip-row">
                        {[...DETAIL_OPTIONS]
                          .sort((a, b) => {
                            const sa =
                              DETAIL_SUGGESTION[request.needs].indexOf(a);
                            const sb =
                              DETAIL_SUGGESTION[request.needs].indexOf(b);
                            const ra = sa === -1 ? Number.MAX_SAFE_INTEGER : sa;
                            const rb = sb === -1 ? Number.MAX_SAFE_INTEGER : sb;
                            if (ra !== rb) return ra - rb;
                            return (
                              DETAIL_OPTIONS.indexOf(a) -
                              DETAIL_OPTIONS.indexOf(b)
                            );
                          })
                          .map((option) => {
                            const chosen = details.includes(option);
                            const suggested =
                              DETAIL_SUGGESTION[request.needs].includes(option);
                            return (
                              <button
                                key={option}
                                type="button"
                                aria-pressed={chosen}
                                className={[
                                  "chip",
                                  chosen ? "chosen" : "",
                                  suggested ? "suggested" : "",
                                ]
                                  .filter(Boolean)
                                  .join(" ")}
                                onClick={() => toggleDetail(option)}
                              >
                                {option}
                              </button>
                            );
                          })}
                      </div>
                      <p className="filter-hint">
                        고른 시설 중 하나라도 있는 곳을 위쪽에 보여줘요. 다 맞는
                        곳이 없어도 결과는 그대로 나와요. 필요한 시설을 모두
                        고를 수 있어요.
                      </p>
                    </>
                  ) : (
                    <p className="filter-hint">
                      {details.length
                        ? `${details.join(" · ")} 순으로 먼저 보여줘요.`
                        : "고르지 않으면 조건에 맞는 곳을 가까운 순서로 보여줘요."}
                    </p>
                  )}
                </fieldset>

                <fieldset className="filter-block">
                  <legend className="filter-legend-row">
                    <span>내 조건 맞춤 (선택)</span>
                    <button
                      type="button"
                      className="text-link inline"
                      onClick={() => setFitOpen((open) => !open)}
                      aria-expanded={fitOpen}
                    >
                      {fitOpen
                        ? "접기"
                        : hasFitProfile(fit)
                          ? "바꾸기"
                          : "적어 보기"}
                    </button>
                  </legend>
                  {fitOpen ? (
                    <FitProfileEditor profile={fit} onChange={changeFit} />
                  ) : (
                    <p className="filter-hint">
                      {hasFitProfile(fit)
                        ? "적어 둔 폭과 턱 높이로 장소마다 맞는지 비교해요."
                        : "휠체어 폭과 넘을 수 있는 턱을 적으면 장소마다 맞는지 비교해요."}
                    </p>
                  )}
                </fieldset>

                <button className="main-cta" disabled={loading}>
                  {loading ? "찾아보는 중" : "선택한 곳 정보 보기"}
                  <span aria-hidden="true">→</span>
                </button>
              </form>
            </section>
          </>
        )}

        {tab === "check" && (
          <>
            {loading && (
              <section className="skeleton" aria-live="polite">
                <p>정보를 찾고 있어요. 30초쯤 걸려요.</p>
                <div className="skeleton-bar" />
                <div className="skeleton-bar short" />
              </section>
            )}

            {error && (
              <p className="notice error" role="alert">
                {error}
              </p>
            )}
            {message && (
              <p className="notice" role="status">
                {message}
              </p>
            )}

            {trip && !loading && (
              <section id="trip-results" className="results" tabIndex={-1}>
                <p className="only-reader" role="status">
                  {displayPlace} 결과 {rows.length}곳을 찾았어요.
                </p>
                <div className="result-title">
                  <div>
                    <p className="kicker">{needSummary[request.needs]}</p>
                    <h2>
                      {displayPlace}
                      {trip.다른_지역 ? " 가까운 곳에서" : "에서"} 확인된 정보
                    </h2>
                  </div>
                </div>

                {trip.다른_지역 && (
                  <section className="coverage-notice">
                    <h3>{displayPlace} 밖에 있는 곳이에요</h3>
                    <p>
                      {displayPlace}에는 이용할 수 있다고 적힌 관광지 자료가 아직
                      없어요. 주소를 확인하고 고르세요.
                    </p>
                  </section>
                )}

                {details.length > 0 && places.length > 0 && (
                  <p className="detail-summary">
                    {matchedCount > 0
                      ? `고른 시설이 확인된 곳 ${matchedCount}곳을 위에 두었어요.`
                      : "고른 시설이 확인된 곳은 아직 없어요. 비슷한 조건의 근처 관광지를 가까운 순서로 보여드려요."}
                  </p>
                )}

                {trip.여행일_날씨?.하늘 ? (
                  <div className="weather-line">
                    <b>방문일 날씨</b>
                    <span>
                      {trip.여행일_날씨.하늘} · {trip.여행일_날씨.최저기온}~
                      {trip.여행일_날씨.최고기온}℃ · 비{" "}
                      {trip.여행일_날씨.강수확률}%
                    </span>
                  </div>
                ) : (
                  <div className="weather-line muted">
                    <b>방문일 날씨</b>
                    <span>
                      {trip.여행일_날씨?.안내?.includes("실패")
                        ? "지금은 날씨를 불러오지 못했어요"
                        : "아직 예보가 나오지 않았어요"}
                    </span>
                  </div>
                )}

                {!!trip.지역_후보?.length && (
                  <section className="coverage-notice" aria-live="polite">
                    <h3>어느 지역인가요?</h3>
                    <p>
                      이름이 같은 지역이 여러 곳이에요. 가실 곳을 골라 주세요.
                    </p>
                    <div className="chip-row">
                      {trip.지역_후보.map((name) => (
                        <button
                          key={name}
                          type="button"
                          className="chip"
                          onClick={() => {
                            const next = { ...request, region: name };
                            setRequest(next);
                            void runSearch(next);
                          }}
                        >
                          {name}
                        </button>
                      ))}
                    </div>
                  </section>
                )}

                {coverage === "not_found" && (
                  <CoverageNotice
                    coverage={coverage}
                    region={trip.지역}
                    place={displayPlace}
                    onReport={() => setReportOpen(true)}
                    onRetry={() => regionInputRef.current?.focus()}
                  />
                )}

                {rows.length > 0 && (
                  <ol className="place-list">
                    {rows.slice(0, 6).map(({ place, matched }, index) => {
                      const trust = trustOf(
                        place.안심포인트,
                        place.검증항목수,
                        place.목적지상태,
                        place.주의사항,
                      );
                      return (
                        <li key={`${place.이름}-${index}`}>
                          <span className="place-index">
                            {String(index + 1).padStart(2, "0")}
                          </span>
                          <article>
                            <h3>{place.이름}</h3>
                            <TrustBadge
                              state={trust}
                              count={place.안심포인트?.length}
                            />
                            <FitPanel result={checkFit(place, fit)} />
                            {details.length > 0 && (
                              <p
                                className={
                                  matched.length
                                    ? "detail-match"
                                    : "detail-match none"
                                }
                              >
                                {matched.length
                                  ? `고른 시설 ${matched.length}/${details.length} 확인 · ${matched.join(", ")}`
                                  : `고른 시설 0/${details.length} · 방문 전 전화로 확인해 주세요`}
                              </p>
                            )}
                            <div className="facts">
                              {place.안심포인트?.length ? (
                                place.안심포인트
                                  .slice(0, 3)
                                  .map((point) => (
                                    <span key={point}>{point}</span>
                                  ))
                              ) : (
                                <span className="fact-empty">
                                  확인된 시설 정보 없음
                                </span>
                              )}
                            </div>
                            <PlaceEvidence place={place} />
                            {place.주소 && (
                              <p className="travel-info">{place.주소}</p>
                            )}
                            <p className="travel-info">
                              {place.허브_km !== undefined
                                ? `출발지에서 ${place.허브_km}km · 약 ${place.허브_분}분`
                                : "이동 정보 없음"}
                            </p>
                            {place.목적지상태 === "not_verified" && (
                              <p className="destination-status warning">
                                이 장소의 공공 접근성 정보는 아직 없어요. 방문
                                전 전화로 확인해 주세요.
                              </p>
                            )}
                            {place.목적지상태 === "needs_check" && (
                              <p className="destination-status caution">
                                이 장소는 찾았지만 선택한 조건에 맞는 시설
                                정보가 충분하지 않아요.
                              </p>
                            )}
                            <p className="source-info">
                              출처 · {place.검증 ?? "공공데이터"}
                              {place.정보수집일
                                ? ` · ${place.정보수집일.replace(/-/g, ". ")}. 수집`
                                : ""}
                            </p>
                            <button
                              type="button"
                              className="outline-button field-check-button"
                              onClick={() => setCheckPlace(place)}
                            >
                              직접 잰 정보 보내기
                            </button>
                          </article>
                        </li>
                      );
                    })}
                  </ol>
                )}

                {rows.length > 0 && (
                  <div className="stay-action-row place-map-row">
                    <button
                      type="button"
                      className="stay-action-button"
                      onClick={() =>
                        void openRegionMap(searchedQuery || trip.지역)
                      }
                    >
                      지도 보기
                    </button>
                    <button
                      type="button"
                      className="stay-action-button"
                      onClick={() => void openNearbyStaysMap(trip.지역)}
                    >
                      근처 숙소
                    </button>
                  </div>
                )}

                {coverage !== "not_found" && (
                  <CoverageNotice
                    coverage={coverage}
                    region={trip.지역}
                    place={displayPlace}
                    onReport={() => setReportOpen(true)}
                    onRetry={() => regionInputRef.current?.focus()}
                  />
                )}

                {trip.추천_숙박 !== undefined && (
                  <section
                    className="nearby-stays"
                    aria-labelledby="nearby-stays-title"
                  >
                    <div className="section-heading-row">
                      <h3 id="nearby-stays-title">가까운 숙소</h3>
                      {trip.추천_숙박.length > 0 && <span>최대 3곳</span>}
                    </div>
                    <p className="nearby-stays-lead">
                      {trip.추천_숙박.length > 0
                        ? "접근성 정보가 확인된 숙소를 먼저 보여드려요. 표시가 없는 숙소는 예약 전에 시설을 확인해 주세요."
                        : "확인된 숙소 정보가 아직 없어요. 지도에서 이 지역의 숙소를 직접 살펴볼 수 있어요."}
                    </p>
                    <div className="stay-list">
                      {trip.추천_숙박.slice(0, 3).map((stay) => {
                        const verified =
                          stay.검증항목수 !== undefined && stay.검증항목수 > 0;
                        return (
                          <article
                            className="stay-card"
                            key={`${stay.이름}-${stay.주소 ?? ""}`}
                          >
                            <div>
                              <h4>{stay.이름}</h4>
                              <span
                                className={
                                  verified
                                    ? "stay-status verified"
                                    : "stay-status"
                                }
                              >
                                {verified
                                  ? "접근성 정보 확인"
                                  : "접근성 미확인"}
                              </span>
                            </div>
                            <p>
                              {stay.거리_m !== undefined
                                ? stay.거리_m >= 1000
                                  ? `약 ${(stay.거리_m / 1000).toFixed(1)}km`
                                  : `약 ${stay.거리_m}m`
                                : "거리 정보 없음"}
                              {stay.주소 ? ` · ${stay.주소}` : ""}
                            </p>
                            <FitPanel result={checkFit(stay, fit, true)} />
                            <PlaceEvidence place={stay} />
                            {verified && stay.안심포인트?.length ? (
                              <div className="facts compact">
                                {stay.안심포인트.slice(0, 2).map((point) => (
                                  <span key={point}>{point}</span>
                                ))}
                              </div>
                            ) : (
                              <p className="stay-warning">
                                경사로·엘리베이터·객실 정보를 숙소에 확인해
                                주세요.
                              </p>
                            )}
                            {stay.좌표?.x && stay.좌표?.y && (
                              <button
                                type="button"
                                className="text-link"
                                onClick={() => void openPlaceMap(stay)}
                              >
                                {settings.mapProvider === "naver"
                                  ? "네이버지도"
                                  : "카카오맵"}
                                에서 보기
                              </button>
                            )}
                          </article>
                        );
                      })}
                    </div>
                  </section>
                )}

                {trip.장애인콜택시?.[0] && (
                  <aside className="support-card">
                    <span>이 지역 이동지원</span>
                    <b>{trip.장애인콜택시[0].센터}</b>
                    <p>
                      {trip.장애인콜택시[0].예약전화 ?? "신청 전화 정보 없음"}
                    </p>
                    <p className="support-hint">
                      지역마다 신청 방법이 달라요. 미리 전화해 보세요.
                    </p>
                  </aside>
                )}

                <div className="result-actions">
                  <button
                    type="button"
                    onClick={() => void saveRoute()}
                    disabled={isSaved || saving || connecting}
                  >
                    {isSaved
                      ? "저장됨"
                      : saving || connecting
                        ? "연결하는 중"
                        : "이 장소 저장"}
                  </button>
                  <button type="button" onClick={shareRoute}>
                    공유
                  </button>
                </div>

                <p className="disclaimer">
                  시설은 바뀌기도 해요. 가시기 전에 전화 한 번 해보세요. 실제와
                  다르면{" "}
                  <button
                    type="button"
                    className="text-link inline"
                    onClick={() => setReportOpen(true)}
                  >
                    제보해 주세요
                  </button>
                  .
                </p>
              </section>
            )}
          </>
        )}

        {tab === "profile" && (
          <DataInfo
            need={request.needs}
            origin={request.origin ?? ""}
            fit={fit}
            onChangeFit={changeFit}
            onClearFit={() => changeFit(EMPTY_FIT)}
            saved={saved}
            connected={authSession !== null}
            connecting={connecting}
            settings={settings}
            onConnect={() => void connectTossAccount("profile")}
            onDisconnect={() => void disconnectTossAccount()}
            onChangeSettings={changeAppSettings}
            onToggleSavedAlert={(id, kind) => void changeSavedAlerts(id, kind)}
            onChooseNeed={chooseNeed}
            onChangeOrigin={changeDefaultOrigin}
            onOpenCheck={startCheck}
            onSelectSaved={chooseSaved}
            onDeleteSaved={removeSaved}
          />
        )}

        {tab === "about" && (
          <DataSources onReport={() => setReportOpen(true)} />
        )}
      </div>

      <AppBannerAd
        suspended={sheetOpen}
        onVisibilityChange={setBannerVisible}
      />

      {checkPlace && (
        <FieldCheckSheet
          place={checkPlace}
          today={todayString()}
          token={authSession?.token}
          byFacility={checkedByFacility}
          onClose={() => {
            setCheckPlace(null);
            setCheckedByFacility(false);
          }}
        />
      )}

      {reportOpen && (
        <ReportSheet
          defaultNeed={request.needs}
          onClose={() => setReportOpen(false)}
        />
      )}
    </main>
  );
}
