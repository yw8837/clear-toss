import {
  NEED_LABEL,
  NEEDS_OPTIONS,
  type Need,
  type SavedRoute,
} from "../types";
import type { AppSettings } from "../lib/storage";
import { moveRadio } from "../lib/a11y";
import { hasFitProfile, type FitProfile } from "../lib/fit";
import { hasTossAccount } from "../lib/platform";
import MyReports from "./MyReports";
import FitProfileEditor from "./FitProfileEditor";

interface Props {
  need: Need;
  origin: string;
  fit: FitProfile;
  onChangeFit: (profile: FitProfile) => void;
  onClearFit: () => void;
  saved: SavedRoute[];
  connected: boolean;
  connecting: boolean;
  settings: AppSettings;
  onConnect: () => void;
  onDisconnect: () => void;
  onChangeSettings: (settings: AppSettings) => void;
  onToggleSavedAlert: (id: string, kind: "weather" | "place") => void;
  onChooseNeed: (need: Need) => void;
  onChangeOrigin: (origin: string) => void;
  onOpenCheck: () => void;
  onSelectSaved: (item: SavedRoute) => void;
  onDeleteSaved: (id: string) => void;
}

function dateLabel(value?: string) {
  if (!value || !/^\d{4}-\d{2}-\d{2}$/.test(value)) return "날짜 미지정";
  return value.replace(/-/g, ". ") + ".";
}

export default function DataInfo({
  need,
  origin,
  fit,
  onChangeFit,
  onClearFit,
  saved,
  connected,
  connecting,
  settings,
  onConnect,
  onDisconnect,
  onChangeSettings,
  onToggleSavedAlert,
  onChooseNeed,
  onChangeOrigin,
  onOpenCheck,
  onSelectSaved,
  onDeleteSaved,
}: Props) {
  return (
    <section className="data-page profile-page">
      <h1>내 정보</h1>
      <p className="data-lead">
        기본 여행 조건과 출발 지역을 설정해요. 이름·연락처·현재 위치는 받지
        않아요.
      </p>

      {hasTossAccount && (
        <section
          className={`settings-card account-card ${connected ? "connected" : ""}`}
          aria-labelledby="account-title"
        >
          <div className="section-heading-row">
            <h2 id="account-title">토스 계정</h2>
            <span>{connected ? "연결됨" : "연결 전"}</span>
          </div>
          {connected ? (
            <>
              <p>저장한 여행과 알림 설정을 이 계정에서 관리해요.</p>
              <button
                type="button"
                className="text-button account-disconnect"
                onClick={onDisconnect}
              >
                이 기기에서 연결 해제
              </button>
            </>
          ) : (
            <>
              <p>
                여행을 저장하고, 날씨나 접근성 정보가 달라졌을 때 알림을 받을 수
                있어요.
              </p>
              {saved.length > 0 && (
                <p className="account-migration-note">
                  이전 버전에서 저장한 여행 {saved.length}개도 연결하면 그대로
                  옮겨져요.
                </p>
              )}
              <button
                type="button"
                className="outline-button"
                onClick={onConnect}
                disabled={connecting}
              >
                {connecting ? "연결하는 중" : "토스 계정 연결하기"}
              </button>
            </>
          )}
        </section>
      )}

      <section className="settings-card" aria-labelledby="default-need-title">
        <h2 id="default-need-title">기본 여행 조건</h2>
        <p>여행지를 찾을 때 먼저 적용할 조건을 골라 주세요.</p>
        <div className="chip-row" role="radiogroup" aria-label="기본 여행 조건" onKeyDown={moveRadio}>
          {NEEDS_OPTIONS.map((option) => (
            <button
              key={option}
              type="button"
              role="radio"
              aria-checked={need === option}
              className={need === option ? "chip chosen" : "chip"}
              onClick={() => onChooseNeed(option)}
            >
              {NEED_LABEL[option]}
            </button>
          ))}
        </div>
        <label className="field profile-origin-field">
          기본 출발 지역 (선택)
          <input
            value={origin}
            onChange={(event) => onChangeOrigin(event.target.value)}
            placeholder="예: 서울역, 강남구"
            maxLength={120}
          />
        </label>
        <p className="field-help">
          입력하면 다음 검색부터 출발 지역에 자동으로 표시돼요.
        </p>
        <button type="button" className="outline-button" onClick={onOpenCheck}>
          여행지 알아보기
        </button>
      </section>

      <section className="settings-card" aria-labelledby="fit-title">
        <h2 id="fit-title">내 조건 맞춤</h2>
        <p>적어 두면 장소마다 들어갈 수 있는지 항목별로 비교해요.</p>
        <FitProfileEditor profile={fit} onChange={onChangeFit} />
        {hasFitProfile(fit) && (
          <button type="button" className="text-button" onClick={onClearFit}>
            적은 값 모두 지우기
          </button>
        )}
      </section>

      <MyReports />

      <section className="saved-section" aria-labelledby="saved-title">
        <div className="section-heading-row">
          <h2 id="saved-title">저장한 여행</h2>
          <span>{saved.length}/20</span>
        </div>
        {saved.length ? (
          saved.map((item) => (
            <div className="saved-item" key={item.id}>
              <button
                type="button"
                className="saved-row"
                onClick={() => onSelectSaved(item)}
              >
                <b>
                  {item.result.지역} · {NEED_LABEL[item.request.needs]}
                </b>
                <span>
                  {dateLabel(item.request.date)} ·{" "}
                  {item.result.추천_관광지?.length ?? 0}곳 보기
                  <span aria-hidden="true">→</span>
                </span>
              </button>
              {connected && (
                <div
                  className="saved-alert-actions"
                  aria-label={`${item.result.지역} 알림 설정`}
                >
                  <button
                    type="button"
                    aria-pressed={item.alerts?.weather === true}
                    onClick={() => onToggleSavedAlert(item.id, "weather")}
                  >
                    날씨 {item.alerts?.weather ? "켜짐" : "꺼짐"}
                  </button>
                  <button
                    type="button"
                    aria-pressed={item.alerts?.place === true}
                    onClick={() => onToggleSavedAlert(item.id, "place")}
                  >
                    정보 {item.alerts?.place ? "켜짐" : "꺼짐"}
                  </button>
                </div>
              )}
              <button
                type="button"
                className="saved-delete"
                onClick={() => onDeleteSaved(item.id)}
                aria-label={`${item.result.지역} 저장 삭제`}
              >
                삭제
              </button>
            </div>
          ))
        ) : (
          <p className="saved-empty">
            {connected
              ? "아직 저장한 여행이 없어요. 결과 화면에서 저장하면 여기에 모여요."
              : hasTossAccount
                ? "여행을 저장하려면 토스 계정을 먼저 연결해 주세요."
                : "아직 저장한 여행이 없어요. 저장한 여행은 이 기기에만 남아요."}
          </p>
        )}
      </section>

      <section
        className="settings-card app-settings"
        aria-labelledby="app-settings-title"
      >
        <h2 id="app-settings-title">앱 설정</h2>

        <fieldset className="settings-fieldset">
          <legend>지도 앱</legend>
          <div
            className="settings-choice-row"
            role="radiogroup"
            aria-label="지도 앱"
            onKeyDown={moveRadio}
          >
            {(["kakao", "naver"] as const).map((provider) => (
              <button
                key={provider}
                type="button"
                role="radio"
                aria-checked={settings.mapProvider === provider}
                className={settings.mapProvider === provider ? "selected" : ""}
                onClick={() =>
                  onChangeSettings({ ...settings, mapProvider: provider })
                }
              >
                {provider === "kakao" ? "카카오맵" : "네이버지도"}
              </button>
            ))}
          </div>
        </fieldset>

        {hasTossAccount && (
          <>
            <div className="settings-toggle-row">
              <div>
                <strong>날씨 변경 알림</strong>
                <span>새로 저장할 여행에 먼저 제안해요.</span>
              </div>
              <button
                type="button"
                role="switch"
                aria-checked={settings.weatherAlertsDefault}
                className={settings.weatherAlertsDefault ? "selected" : ""}
                onClick={() =>
                  onChangeSettings({
                    ...settings,
                    weatherAlertsDefault: !settings.weatherAlertsDefault,
                  })
                }
              >
                {settings.weatherAlertsDefault ? "켬" : "끔"}
              </button>
            </div>

            <div className="settings-toggle-row">
              <div>
                <strong>접근성 정보 알림</strong>
                <span>경사로·엘리베이터 정보가 달라지면 알려드려요.</span>
              </div>
              <button
                type="button"
                role="switch"
                aria-checked={settings.placeAlertsDefault}
                className={settings.placeAlertsDefault ? "selected" : ""}
                onClick={() =>
                  onChangeSettings({
                    ...settings,
                    placeAlertsDefault: !settings.placeAlertsDefault,
                  })
                }
              >
                {settings.placeAlertsDefault ? "켬" : "끔"}
              </button>
            </div>
          </>
        )}

        <div className="settings-row">
          <span>앱 언어</span>
          <b>한국어</b>
        </div>
      </section>
    </section>
  );
}
