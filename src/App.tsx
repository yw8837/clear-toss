import { useEffect, useMemo, useRef, useState } from "react";
import { recommendTrip } from "./lib/api";
import { openExternal, shareText } from "./lib/platform";
import {
  loadProfile,
  loadSavedRoutes,
  saveProfile,
  saveSavedRoutes,
} from "./lib/storage";
import {
  NEEDS_OPTIONS,
  type Need,
  type RecommendationResponse,
  type SavedRoute,
  type TripRequest,
} from "./types";
import "./app.css";

type Tab = "explore" | "routes" | "saved";
type Trust = "verified" | "partial" | "unknown";
const initial = loadProfile();
const convenience: Record<Need, string[]> = {
  휠체어: ["계단 없는 출입", "엘리베이터", "장애인 화장실"],
  영유아: ["유아차 이동", "수유실", "기저귀교환대"],
  임산부: ["휴식 공간", "가까운 화장실", "엘리베이터"],
  고령: ["계단 없는 출입", "휴식 공간", "가까운 교통"],
};

function trustOf(points?: string[], verifiedCount?: number): Trust {
  const count = verifiedCount ?? points?.length ?? 0;
  if (!count) return "unknown";
  return count >= 3 ? "verified" : "partial";
}

function tripTrustOf(trip?: RecommendationResponse["data"]): Trust {
  const places = trip?.추천_관광지 ?? [];
  if (!places.length) return "unknown";

  const states = places.map((place) =>
    trustOf(place.안심포인트, place.검증항목수),
  );
  if (states.every((state) => state === "verified")) return "verified";
  return states.some((state) => state !== "unknown") ? "partial" : "unknown";
}

function TrustBadge({ state, count }: { state: Trust; count?: number }) {
  const label =
    state === "verified"
      ? `검증됨${count ? ` · ${count}개 확인` : ""}`
      : state === "partial"
        ? "일부 확인"
        : "정보 부족";
  const symbol = state === "verified" ? "✓" : state === "partial" ? "!" : "?";
  return (
    <span className={`trust ${state}`} aria-label={label}>
      <b aria-hidden="true">{symbol}</b>
      {label}
    </span>
  );
}

export default function App() {
  const [tab, setTab] = useState<Tab>("explore");
  const [profileOpen, setProfileOpen] = useState(false);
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
  const trip = response?.data;
  const isSaved = useMemo(
    () =>
      !!trip &&
      saved.some(
        (item) =>
          item.result.지역 === trip.지역 &&
          item.request.needs === request.needs,
      ),
    [trip, saved, request.needs],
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
    if (!request.region.trim()) return setError("여행할 지역을 입력해 주세요.");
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
        e instanceof Error ? e.message : "지금은 코스를 만들 수 없어요.",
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
    setMessage("내 코스에 저장했어요.");
  }
  async function shareRoute() {
    if (!trip) return;
    try {
      await shareText(
        `${trip.지역} 안심 코스`,
        `${trip.지역} · ${request.needs}\n${trip.추천_관광지.map((p, i) => `${i + 1}. ${p.이름}`).join("\n")}`,
      );
      setMessage("코스 정보를 공유했어요.");
    } catch {
      setMessage("이 기기에서는 공유를 완료할 수 없어요.");
    }
  }
  function chooseSaved(item: SavedRoute) {
    setRequest(item.request);
    setResponse({
      data: item.result,
      meta: { mode: "demo", source: "내 저장 코스", updatedAt: item.createdAt },
    });
    setTab("explore");
  }

  return (
    <main className="cr-app">
      <header className="topbar">
        <div className="wordmark">
          <span className="mark">C</span>
          <strong>클리어루트</strong>
        </div>
        <button
          type="button"
          className="profile-button"
          onClick={openProfile}
          aria-label="내 여행 조건 수정"
        >
          <span>내 조건</span>
          <b>{request.needs}</b>
        </button>
      </header>
      {tab === "explore" && (
        <>
          <section className="intro">
            <p className="kicker">ACCESSIBLE TRAVEL</p>
            <h1>
              어디든 가기 전에,
              <br />
              <em>갈 수 있는지</em>부터.
            </h1>
            <p>내게 필요한 편의를 기준으로 장소와 이동 동선을 찾아드려요.</p>
          </section>
          <section className="search-panel" aria-labelledby="search-heading">
            <h2 id="search-heading">여행 계획하기</h2>
            <form onSubmit={search}>
              <label>
                어디로 떠날까요?
                <input
                  value={request.region}
                  onChange={(e) =>
                    setRequest({ ...request, region: e.target.value })
                  }
                  placeholder="지역 또는 관광지"
                />
              </label>
              <div className="row-fields">
                <label>
                  날짜
                  <input
                    type="date"
                    value={request.date ?? ""}
                    onChange={(e) =>
                      setRequest({ ...request, date: e.target.value })
                    }
                  />
                </label>
                <label>
                  출발지
                  <input
                    value={request.origin ?? ""}
                    onChange={(e) =>
                      setRequest({ ...request, origin: e.target.value })
                    }
                    placeholder="선택"
                  />
                </label>
              </div>
              <div className="profile-summary">
                <span>내 조건</span>
                <div>
                  {convenience[request.needs].slice(0, 2).map((v) => (
                    <i key={v}>{v}</i>
                  ))}
                  <button type="button" onClick={openProfile}>
                    수정
                  </button>
                </div>
              </div>
              <button className="main-cta" disabled={loading}>
                {loading ? "코스를 확인하는 중" : "안심 코스 추천받기"}
                <span>→</span>
              </button>
            </form>
          </section>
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
          {!trip && (
            <section className="principle-strip">
              <span>01</span>
              <p>
                <b>확인된 정보만 보여드려요.</b>
                <br />
                정보가 없으면, 없다고 알려드려요.
              </p>
            </section>
          )}
          {trip && (
            <section className="results" aria-live="polite">
              <div className="result-title">
                <div>
                  <p className="kicker">{request.needs} 여행</p>
                  <h2>{trip.지역}의 갈 만한 곳</h2>
                </div>
                <TrustBadge state={tripTrustOf(trip)} />
              </div>
              {trip.여행일_날씨?.하늘 && (
                <div className="weather-line">
                  <b>여행 날씨</b>
                  <span>
                    {trip.여행일_날씨.하늘} · {trip.여행일_날씨.최저기온}–
                    {trip.여행일_날씨.최고기온}℃ · 비{" "}
                    {trip.여행일_날씨.강수확률}%
                  </span>
                </div>
              )}
              <div
                className="mode-tabs"
                role="group"
                aria-label="결과 보기 방식"
              >
                <button type="button" className="selected" aria-pressed="true">
                  목록
                </button>
                <button
                  type="button"
                  disabled
                  aria-pressed="false"
                  aria-label="지도 보기 준비 중"
                >
                  지도
                </button>
                <button type="button" onClick={openProfile}>
                  필터
                </button>
              </div>
              <ol className="place-list">
                {trip.추천_관광지.slice(0, 6).map((place, index) => {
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
                          {place.안심포인트?.slice(0, 3).map((point) => (
                            <span key={point}>{point}</span>
                          ))}
                        </div>
                        <p className="travel-info">
                          {place.허브_km !== undefined
                            ? `출발지에서 ${place.허브_km}km · 약 ${place.허브_분}분`
                            : "이동 정보 확인 중"}
                        </p>
                        <p className="source-info">
                          출처 · {place.검증 ?? "정보 확인 필요"}
                        </p>
                        {place.좌표?.x && place.좌표?.y && (
                          <button
                            className="text-link"
                            onClick={() =>
                              openExternal(
                                `https://map.kakao.com/link/to/${encodeURIComponent(place.이름)},${place.좌표?.y},${place.좌표?.x}`,
                              )
                            }
                          >
                            길찾기
                          </button>
                        )}
                      </article>
                    </li>
                  );
                })}
              </ol>
              {trip.장애인콜택시?.[0] && (
                <aside className="support-card">
                  <span>이동지원</span>
                  <b>{trip.장애인콜택시[0].센터}</b>
                  <p>
                    {trip.장애인콜택시[0].예약전화 ?? "예약 정보 확인 필요"}
                  </p>
                </aside>
              )}
              <div className="result-actions">
                <button onClick={saveRoute} disabled={isSaved}>
                  {isSaved ? "저장됨" : "내 코스 저장"}
                </button>
                <button onClick={shareRoute}>공유</button>
              </div>
              <p className="disclaimer">
                시설 정보는 변동될 수 있어요. 출발 전 운영 여부와 필요한
                편의시설을 다시 확인해 주세요.
              </p>
            </section>
          )}
        </>
      )}
      {tab === "routes" && (
        <section className="empty-page">
          <p className="kicker">MY ROUTES</p>
          <h1>내 코스</h1>
          {saved.length ? (
            saved.map((item) => (
              <button
                className="saved-row"
                key={item.id}
                onClick={() => chooseSaved(item)}
              >
                <b>
                  {item.result.지역} · {item.request.needs}
                </b>
                <span>{item.result.추천_관광지.length}곳 둘러보기 →</span>
              </button>
            ))
          ) : (
            <p>저장한 코스가 없어요. 탐색에서 첫 안심 코스를 만들어 보세요.</p>
          )}
        </section>
      )}
      {tab === "saved" && (
        <section className="empty-page">
          <p className="kicker">SAVED</p>
          <h1>저장</h1>
          <p>장소 저장 기능은 다음 업데이트에서 내 코스와 분리해 제공합니다.</p>
          <button className="outline-button" onClick={() => setTab("explore")}>
            장소 탐색하기
          </button>
        </section>
      )}
      <nav className="bottom-nav" aria-label="주요 메뉴">
        {(
          [
            ["explore", "탐색", "⌕"],
            ["routes", "내 코스", "◫"],
            ["saved", "저장", "♡"],
          ] as const
        ).map(([id, label, icon]) => (
          <button
            key={id}
            className={tab === id ? "active" : ""}
            onClick={() => setTab(id)}
          >
            <span aria-hidden="true">{icon}</span>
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
            onClick={(e) => e.stopPropagation()}
          >
            <div className="sheet-handle" />
            <button
              type="button"
              className="sheet-close"
              onClick={() => setProfileOpen(false)}
              aria-label="여행 조건 수정 닫기"
            >
              닫기
            </button>
            <p className="kicker">MY ACCESSIBILITY</p>
            <h2 id="profile-heading">
              누구와 어떻게
              <br />
              여행하나요?
            </h2>
            <p>진단명 대신 필요한 편의를 선택해요. 언제든 바꿀 수 있어요.</p>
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
            <button className="main-cta" onClick={() => setProfileOpen(false)}>
              이 조건으로 둘러보기 <span>→</span>
            </button>
          </section>
        </div>
      )}
    </main>
  );
}
