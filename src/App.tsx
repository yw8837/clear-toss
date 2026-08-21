import { useEffect, useMemo, useRef, useState } from "react";
import { useDialog } from "@toss/tds-mobile";
import { recommendTrip } from "./lib/api";
import { sortByDetails } from "./lib/detail";
import { resolveEntryPath } from "./lib/entry";
import {
  openExternal,
  readInitialSchemeUrl,
  shareText,
} from "./lib/platform";
import { ensureUserKey } from "./lib/user-key";
import {
  loadProfile,
  loadSavedRoutes,
  saveProfile,
  saveSavedRoutes,
} from "./lib/storage";
import CoverageNotice from "./components/CoverageNotice";
import DataInfo from "./components/DataInfo";
import { searchReportLocations, type ReportLocation } from "./lib/api";
import DataSources from "./components/DataSources";
import ReportSheet from "./components/ReportSheet";
import {
  DETAIL_OPTIONS,
  DETAIL_SUGGESTION,
  NEED_LABEL,
  NEEDS_OPTIONS,
  type Coverage,
  type DetailOption,
  type Need,
  type RecommendationResponse,
  type SavedRoute,
  type TripRequest,
} from "./types";
import "./App.css";

type Tab = "home" | "check" | "about" | "profile";
type Trust = "verified" | "partial" | "unknown";

const initial = loadProfile();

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
): Trust {
  // 입력한 목적지를 공공데이터에서 그대로 찾아낸 경우는 확인된 것으로 본다.
  if (destinationState === "verified") return "verified";
  const count = verifiedCount ?? points?.length ?? 0;
  if (!count) return "unknown";
  return count >= 3 ? "verified" : "partial";
}

function TrustBadge({ state, count }: { state: Trust; count?: number }) {
  const label =
    state === "verified"
      ? `확인됨${count ? ` · ${count}개 항목` : ""}`
      : state === "partial"
        ? "일부 확인"
        : "정보 없음";
  const symbol = state === "verified" ? "✓" : state === "partial" ? "!" : "?";
  return (
    <span className={`trust ${state}`}>
      <b aria-hidden="true">{symbol}</b>
      {label}
    </span>
  );
}

/** 브랜드 심볼: 상승하는 경로와 검증을 뜻하는 체크. */
function BrandMark() {
  return (
    <svg
      className="brand-mark"
      viewBox="0 0 40 40"
      role="img"
      aria-label="클리어루트"
    >
      <defs>
        <linearGradient id="cr-grad" x1="0" y1="1" x2="1" y2="0">
          <stop offset="0%" stopColor="#2DD4BF" />
          <stop offset="100%" stopColor="#3B82F6" />
        </linearGradient>
      </defs>
      <path
        d="M6 27.5C11 27.5 13.5 13.5 24.2 13.5"
        fill="none"
        stroke="url(#cr-grad)"
        strokeWidth="4.6"
        strokeLinecap="round"
      />
      <path
        d="M22.2 17.6 25.1 21.3 32.7 11.7"
        fill="none"
        stroke="#2DD4BF"
        strokeWidth="4.6"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}

export default function App() {
  const { openConfirm } = useDialog();
  const [tab, setTab] = useState<Tab>("home");
  const [reportOpen, setReportOpen] = useState(false);
  const [detailOpen, setDetailOpen] = useState(initial.details.length > 0);
  const [request, setRequest] = useState<TripRequest>({
    region: initial.region,
    needs: initial.need,
    details: initial.details,
    origin: initial.origin,
    date: todayString(),
  });
  const [response, setResponse] = useState<RecommendationResponse | null>(null);
  const [saved, setSaved] = useState<SavedRoute[]>(loadSavedRoutes());
  const [loading, setLoading] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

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
  const rows = useMemo(
    () => sortByDetails(trip?.추천_관광지 ?? [], details, searchedRegion),
    [trip, details, searchedRegion],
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
          : [...current, option].slice(0, 4),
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
        setPlaceNotice("찾은 결과가 없어요. 적은 그대로 바로 알아볼 수도 있어요.");
      }
    } catch {
      setPlaceNotice("지금은 장소를 찾지 못했어요. 적은 그대로 알아보기를 눌러 주세요.");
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
    if (!request.region.trim()) {
      setError("어디에 가시는지 입력해 주세요.");
      regionInputRef.current?.focus();
      return;
    }

    setLoading(true);
    setError("");
    setMessage("");
    saveProfile({
      region: "",
      origin: request.origin ?? "",
      need: request.needs,
      details,
    });
    try {
      setResponse(
        await recommendTrip({ ...request, region: request.region.trim() }),
      );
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

  function saveRoute() {
    if (!trip || isSaved) return;
    const next = [
      {
        id: crypto.randomUUID(),
        createdAt: new Date().toISOString(),
        request,
        result: trip,
      },
      ...saved,
    ].slice(0, 20);
    setSaved(next);
    saveSavedRoutes(next);
    setMessage("저장했어요. 저장 탭에서 다시 볼 수 있어요.");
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
      );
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

    const next = saved.filter((item) => item.id !== id);
    setSaved(next);
    saveSavedRoutes(next);
    setMessage("저장한 여행을 지웠어요.");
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

  return (
    <main className="cr-app">
      <header className="topbar">
        <div className="wordmark">
          <BrandMark />
          <span className="wordmark-text">
            <strong>클리어루트</strong>
            <small>장벽 없는 여행 도우미</small>
          </span>
        </div>
        <button
          type="button"
          className="profile-shortcut"
          onClick={() => setTab("profile")}
          aria-label="내 정보와 앱 설정 보기"
        >
          내 정보
        </button>
      </header>

      {tab === "home" && (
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
              <p>비 오는 날은 다니기 훨씬 힘들어요. 가는 날 날씨를 미리 봐요.</p>
            </article>
            <article>
              <h2>같이 채워요</h2>
              <p>정보가 없거나 실제와 다르면 사진 찍어 보내주세요.</p>
            </article>
          </section>

          <section className="principle-strip" aria-label="클리어루트 정보 안내">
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
          <button type="button" className="outline-button" onClick={startCheck}>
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
              {placeNotice && <p className="location-error">{placeNotice}</p>}
              {placeResults.length > 0 && (
                <ul className="location-results" aria-label="가실 곳 검색 결과">
                  {placeResults.map((place) => (
                    <li key={`${place.name}-${place.x}-${place.y}`}>
                      <button type="button" onClick={() => choosePlace(place)}>
                        <b>{place.name}</b>
                        <span>{place.address}</span>
                      </button>
                    </li>
                  ))}
                </ul>
              )}
              <div className="row-fields">
                <label className="field">
                  가시는 날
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
                  출발 지역 (선택)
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
                <div className="chip-row" role="radiogroup" aria-label="여행 조건">
                  {NEEDS_OPTIONS.map((need) => (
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
                      {DETAIL_OPTIONS.map((option) => {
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
                      고른 시설이 있는 곳을 위쪽에 보여줘요. 다 맞는 곳이 없어도
                      결과는 그대로 나와요. 최대 4개까지 고를 수 있어요.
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
            <section className="results" aria-live="polite">
              <div className="result-title">
                <div>
                  <p className="kicker">{needSummary[request.needs]}</p>
                  <h2>{trip.지역}에서 확인된 정보</h2>
                </div>
              </div>

              {details.length > 0 && places.length > 0 && (
                <p className="detail-summary">
                  {matchedCount > 0
                    ? `고른 시설이 확인된 곳 ${matchedCount}곳을 위에 두었어요.`
                    : "고른 시설이 확인된 곳은 아직 없어요. 가까운 순서로 보여드려요."}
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
                  <span>아직 예보가 나오지 않았어요</span>
                </div>
              )}

              <CoverageNotice
                coverage={coverage}
                region={trip.지역}
                onReport={() => setReportOpen(true)}
                onRetry={() => regionInputRef.current?.focus()}
              />

              {rows.length > 0 && (
                <ol className="place-list">
                  {rows.slice(0, 6).map(({ place, matched }, index) => {
                    const trust = trustOf(
                      place.안심포인트,
                      place.검증항목수,
                      place.목적지상태,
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
                                .map((point) => <span key={point}>{point}</span>)
                            ) : (
                              <span className="fact-empty">
                                확인된 시설 정보 없음
                              </span>
                            )}
                          </div>
                          <p className="travel-info">
                            {place.허브_km !== undefined
                              ? `출발지에서 ${place.허브_km}km · 약 ${place.허브_분}분`
                              : "이동 정보 없음"}
                          </p>
                          {place.목적지상태 === "not_verified" && (
                            <p className="destination-status warning">
                              이 장소의 공공 접근성 정보는 아직 없어요. 방문 전
                              전화로 확인해 주세요.
                            </p>
                          )}
                          {place.목적지상태 === "needs_check" && (
                            <p className="destination-status caution">
                              이 장소는 찾았지만 선택한 조건에 맞는 시설 정보가
                              충분하지 않아요.
                            </p>
                          )}
                          <p className="source-info">
                            출처 · {place.검증 ?? "공공데이터"}
                          </p>
                          {place.좌표?.x && place.좌표?.y && (
                            <button
                              type="button"
                              className="text-link"
                              onClick={() =>
                                openExternal(
                                  `https://map.kakao.com/link/map/${encodeURIComponent(place.이름)},${place.좌표?.y},${place.좌표?.x}`,
                                )
                              }
                            >
                              지도에서 위치 보기
                            </button>
                          )}
                        </article>
                      </li>
                    );
                  })}
                </ol>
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
                <button type="button" onClick={saveRoute} disabled={isSaved}>
                  {isSaved ? "저장됨" : "이 장소 저장"}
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
          saved={saved}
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

      <nav className="bottom-nav" aria-label="주요 메뉴">
        {(
          [
            ["home", "홈"],
            ["check", "알아보기"],
            ["about", "앱 정보"],
          ] as const
        ).map(([id, label]) => (
          <button
            key={id}
            type="button"
            className={tab === id ? "active" : ""}
            aria-current={tab === id ? "page" : undefined}
            onClick={() => setTab(id)}
          >
            {label}
          </button>
        ))}
      </nav>

      {reportOpen && (
        <ReportSheet
          defaultNeed={request.needs}
          onClose={() => setReportOpen(false)}
        />
      )}
    </main>
  );
}
