import { useEffect, useMemo, useRef, useState } from "react";
import { recommendTrip } from "./lib/api";
import { openExternal, shareText } from "./lib/platform";
import {
  loadProfile,
  loadSavedRoutes,
  saveProfile,
  saveSavedRoutes,
} from "./lib/storage";
import CoverageNotice from "./components/CoverageNotice";
import DataInfo from "./components/DataInfo";
import ReportSheet from "./components/ReportSheet";
import {
  NEEDS_OPTIONS,
  type Coverage,
  type Need,
  type RecommendationResponse,
  type SavedRoute,
  type TripRequest,
} from "./types";
import "./App.css";

type Tab = "home" | "check" | "saved" | "info";
type Trust = "verified" | "partial" | "unknown";

const initial = loadProfile();

const convenience: Record<Need, string[]> = {
  휠체어: ["계단 없는 출입", "엘리베이터", "장애인 화장실"],
  영유아: ["유아차 이동", "수유실", "기저귀교환대"],
  임산부: ["휴식 공간", "가까운 화장실", "엘리베이터"],
  고령: ["계단 없는 출입", "휴식 공간", "가까운 교통"],
};

const needSummary: Record<Need, string> = {
  휠체어: "휠체어로 이동해요",
  영유아: "유아차와 함께 가요",
  임산부: "임신 중이에요",
  고령: "어르신과 함께 가요",
};

function todayString() {
  const now = new Date();
  const offset = now.getTimezoneOffset() * 60000;
  return new Date(now.getTime() - offset).toISOString().slice(0, 10);
}

function trustOf(points?: string[], verifiedCount?: number): Trust {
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
          <stop offset="0%" stopColor="#5DA8F7" />
          <stop offset="100%" stopColor="#2DD4BF" />
        </linearGradient>
      </defs>
      <path
        d="M5 25.5c3.2 1.6 6.1.4 8.6-3.6 1.7-2.7 3.3-4 4.9-3.9"
        fill="none"
        stroke="url(#cr-grad)"
        strokeWidth="4.4"
        strokeLinecap="round"
      />
      <path
        d="M17.6 18.4 23 25.8 35 9.8"
        fill="none"
        stroke="url(#cr-grad)"
        strokeWidth="4.4"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}

/** 앱인토스 공식 배너 광고 자리. 화면당 1개만 배치한다. */
function AdSlot({ label }: { label: string }) {
  return (
    <div className="ad-slot" role="complementary" aria-label={`광고 ${label}`}>
      <span className="ad-badge">Ad</span>
      <span className="ad-text">광고 영역</span>
    </div>
  );
}

export default function App() {
  const [tab, setTab] = useState<Tab>("home");
  const [profileOpen, setProfileOpen] = useState(false);
  const [reportOpen, setReportOpen] = useState(false);
  const [request, setRequest] = useState<TripRequest>({
    region: initial.region,
    needs: initial.need,
    origin: "",
    date: "",
  });
  const [response, setResponse] = useState<RecommendationResponse | null>(null);
  const [saved, setSaved] = useState<SavedRoute[]>(loadSavedRoutes());
  const [loading, setLoading] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  const profileTriggerRef = useRef<{ element: HTMLButtonElement | null }>({
    element: null,
  });
  const profileDialogRef = useRef<HTMLElement>(null);
  const regionInputRef = useRef<HTMLInputElement>(null);

  const trip = response?.data;
  const coverage: Coverage = response?.meta.coverage ?? "ok";
  const places = trip?.추천_관광지 ?? [];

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

  function openProfile(event: React.MouseEvent<HTMLButtonElement>) {
    profileTriggerRef.current.element = event.currentTarget;
    setProfileOpen(true);
  }

  useEffect(() => {
    if (!profileOpen) return;

    const dialog = profileDialogRef.current;
    const previousFocus = document.activeElement as HTMLElement | null;
    const fallbackTrigger = profileTriggerRef.current.element;
    const previousOverflow = document.body.style.overflow;
    const focusableSelector =
      'button:not([disabled]), input:not([disabled]), [href], select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])';
    const getFocusable = () =>
      dialog
        ? Array.from(dialog.querySelectorAll<HTMLElement>(focusableSelector))
        : [];
    const focusFrame = window.requestAnimationFrame(() => {
      getFocusable()[0]?.focus();
    });

    document.body.style.overflow = "hidden";

    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") {
        event.preventDefault();
        setProfileOpen(false);
        return;
      }
      if (event.key !== "Tab") return;

      const focusable = getFocusable();
      if (!focusable.length) {
        event.preventDefault();
        dialog?.focus();
        return;
      }

      const first = focusable[0];
      const last = focusable[focusable.length - 1];
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
    }

    document.addEventListener("keydown", handleKeyDown);
    return () => {
      window.cancelAnimationFrame(focusFrame);
      document.removeEventListener("keydown", handleKeyDown);
      document.body.style.overflow = previousOverflow;
      window.requestAnimationFrame(() => {
        if (previousFocus && document.contains(previousFocus)) {
          previousFocus.focus();
        } else {
          fallbackTrigger?.focus();
        }
      });
    };
  }, [profileOpen]);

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
    saveProfile({ region: request.region.trim(), need: request.needs });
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
        `${trip.지역} · ${request.needs}\n${lines}`,
      );
      setMessage("확인한 정보를 공유했어요.");
    } catch {
      setMessage("이 기기에서는 공유를 완료할 수 없어요.");
    }
  }

  function chooseSaved(item: SavedRoute) {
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
    setTab("check");
    window.requestAnimationFrame(() => regionInputRef.current?.focus());
  }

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
          className="profile-button"
          onClick={openProfile}
          aria-label="필요한 편의·이동 조건 바꾸기"
        >
          <span>필요한 조건</span>
          <b>{request.needs}</b>
        </button>
      </header>

      {tab === "home" && (
        <>
          <section className="intro">
            <p className="kicker">ACCESSIBLE TRAVEL</p>
            <h1>
              그날 그곳에,
              <br />
              <em>갈 수 있는지</em> 먼저 확인해요.
            </h1>
            <p>
              휠체어를 타거나, 유아차를 끌거나, 어르신과 함께 이동하는 분을 위한
              여행 도우미예요.
            </p>
            <button type="button" className="main-cta" onClick={startCheck}>
              목적지 방문 전 확인하기 <span aria-hidden="true">→</span>
            </button>
          </section>

          <section className="feature-grid" aria-label="확인할 수 있는 정보">
            <article>
              <span className="feature-icon" aria-hidden="true">
                ♿
              </span>
              <h2>장소 접근성</h2>
              <p>
                경사로와 엘리베이터, 장애인 화장실과 주차구역이 있는지 항목별로
                알려줘요.
              </p>
            </article>
            <article>
              <span className="feature-icon" aria-hidden="true">
                🚕
              </span>
              <h2>가는 방법</h2>
              <p>
                그 지역 장애인콜택시 신청 전화와 가까운 역·터미널을 확인할 수
                있어요.
              </p>
            </article>
            <article>
              <span className="feature-icon" aria-hidden="true">
                ☂
              </span>
              <h2>그날 날씨</h2>
              <p>
                비나 눈이 오면 이동이 훨씬 어려워요. 날씨를 보고 일정을 조정할
                수 있어요.
              </p>
            </article>
            <article>
              <span className="feature-icon" aria-hidden="true">
                ✎
              </span>
              <h2>직접 제보</h2>
              <p>
                우리 동네 정보가 없거나 실제와 다르면 사진과 함께 알려줄 수
                있어요.
              </p>
            </article>
          </section>

          <section className="principle-strip">
            <span>01</span>
            <p>
              <b>확인된 정보만 보여드려요.</b>
              <br />
              확인되지 않은 항목은 정보 없음으로 표시해요.
            </p>
          </section>

          <AdSlot label="홈 하단" />
        </>
      )}

      {tab === "check" && (
        <>
          <section className="search-panel" aria-labelledby="search-heading">
            <h1 id="search-heading">목적지 방문 전 확인하기</h1>
            <form onSubmit={search}>
              <label className="field">
                어디에 가시나요?
                <input
                  ref={regionInputRef}
                  value={request.region}
                  onChange={(event) =>
                    setRequest({ ...request, region: event.target.value })
                  }
                  placeholder="예: 강릉, 해운대, 국립중앙박물관"
                  maxLength={80}
                />
              </label>
              <div className="row-fields">
                <label className="field">
                  언제 가시나요?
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
                  어디서 출발하나요?
                  <input
                    value={request.origin ?? ""}
                    onChange={(event) =>
                      setRequest({ ...request, origin: event.target.value })
                    }
                    placeholder="선택"
                    maxLength={120}
                  />
                </label>
              </div>
              <div className="profile-summary">
                <span>필요한 편의·이동 조건</span>
                <div>
                  <i>{needSummary[request.needs]}</i>
                  <button
                    type="button"
                    onClick={openProfile}
                    aria-label="필요한 편의·이동 조건 바꾸기"
                  >
                    바꾸기
                  </button>
                </div>
              </div>
              <button className="main-cta" disabled={loading}>
                {loading ? "공공데이터를 확인하는 중" : "방문 가능한지 확인하기"}
                <span aria-hidden="true">→</span>
              </button>
            </form>
          </section>

          {loading && (
            <section className="skeleton" aria-live="polite">
              <p>
                공공데이터를 확인하고 있어요. 최대 30초 정도 걸릴 수 있어요.
              </p>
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

              {trip.여행일_날씨?.하늘 ? (
                <div className="weather-line">
                  <b>방문일 날씨</b>
                  <span>
                    {trip.여행일_날씨.하늘} · {trip.여행일_날씨.최저기온}–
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

              {places.length > 0 && (
                <ol className="place-list">
                  {places.slice(0, 6).map((place, index) => {
                    const trust = trustOf(place.안심포인트, place.검증항목수);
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
                          <p className="source-info">
                            출처 · {place.검증 ?? "공공데이터"}
                          </p>
                          {place.좌표?.x && place.좌표?.y && (
                            <button
                              type="button"
                              className="text-link"
                              onClick={() =>
                                openExternal(
                                  `https://map.kakao.com/link/to/${encodeURIComponent(place.이름)},${place.좌표?.y},${place.좌표?.x}`,
                                )
                              }
                            >
                              지도에서 길찾기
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
                    지역마다 신청 방법과 운영 시간이 달라요. 미리 확인해 주세요.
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
                시설 정보는 변동될 수 있어요. 방문 전 운영 여부와 필요한
                편의시설을 다시 확인해 주세요. 실제와 다르면{" "}
                <button
                  type="button"
                  className="text-link inline"
                  onClick={() => setReportOpen(true)}
                >
                  제보해 주세요
                </button>
                .
              </p>

              <AdSlot label="결과 하단" />
            </section>
          )}
        </>
      )}

      {tab === "saved" && (
        <section className="empty-page">
          <p className="kicker">SAVED</p>
          <h1>저장한 곳</h1>
          {saved.length ? (
            saved.map((item) => (
              <button
                type="button"
                className="saved-row"
                key={item.id}
                onClick={() => chooseSaved(item)}
              >
                <b>
                  {item.result.지역} · {item.request.needs}
                </b>
                <span>
                  {item.result.추천_관광지?.length ?? 0}곳 다시 보기{" "}
                  <span aria-hidden="true">→</span>
                </span>
              </button>
            ))
          ) : (
            <p>
              저장한 곳이 없어요. 목적지를 확인한 뒤 저장하면 여기에서 다시 볼
              수 있어요.
            </p>
          )}
          <button type="button" className="outline-button" onClick={startCheck}>
            목적지 확인하러 가기
          </button>
        </section>
      )}

      {tab === "info" && <DataInfo onReport={() => setReportOpen(true)} />}

      <nav className="bottom-nav" aria-label="주요 메뉴">
        {(
          [
            ["home", "홈"],
            ["check", "확인하기"],
            ["saved", "저장"],
            ["info", "정보"],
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

      {profileOpen && (
        <div
          className="sheet-backdrop"
          role="presentation"
          onClick={() => setProfileOpen(false)}
        >
          <section
            className="profile-sheet"
            role="dialog"
            aria-modal="true"
            aria-labelledby="profile-heading"
            tabIndex={-1}
            ref={profileDialogRef}
            onClick={(event) => event.stopPropagation()}
          >
            <div className="sheet-handle" />
            <button
              type="button"
              className="sheet-close"
              onClick={() => setProfileOpen(false)}
              aria-label="조건 바꾸기 닫기"
            >
              닫기
            </button>
            <p className="kicker">MY ACCESSIBILITY</p>
            <h2 id="profile-heading">
              어떤 편의가
              <br />
              필요하세요?
            </h2>
            <p>진단명 대신 필요한 편의를 골라요. 언제든 바꿀 수 있어요.</p>
            <div className="need-options">
              {NEEDS_OPTIONS.map((need) => (
                <button
                  key={need}
                  className={request.needs === need ? "chosen" : ""}
                  type="button"
                  aria-pressed={request.needs === need}
                  onClick={() => setRequest({ ...request, needs: need })}
                >
                  {need}
                  <span>{convenience[need][0]}</span>
                </button>
              ))}
            </div>
            <button
              type="button"
              className="main-cta"
              onClick={() => setProfileOpen(false)}
            >
              이 조건으로 확인하기 <span aria-hidden="true">→</span>
            </button>
          </section>
        </div>
      )}

      {reportOpen && (
        <ReportSheet
          defaultPlace={places[0]?.이름 ?? ""}
          defaultAddress={trip?.지역 ?? request.region}
          defaultNeed={request.needs}
          onClose={() => setReportOpen(false)}
        />
      )}
    </main>
  );
}
