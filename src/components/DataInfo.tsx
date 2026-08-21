import {
  NEED_LABEL,
  NEEDS_OPTIONS,
  type Need,
  type SavedRoute,
} from "../types";

interface Props {
  need: Need;
  origin: string;
  saved: SavedRoute[];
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
  saved,
  onChooseNeed,
  onChangeOrigin,
  onOpenCheck,
  onSelectSaved,
  onDeleteSaved,
}: Props) {
  return (
    <section className="data-page profile-page">
      <p className="kicker">MY SETTINGS</p>
      <h1>내 정보</h1>
      <p className="data-lead">
        로그인 없이 이 기기에서만 기본 여행 조건과 저장 목록을 관리해요.
        이름·연락처·현재 위치는 받지 않아요.
      </p>

      <section className="settings-card" aria-labelledby="default-need-title">
        <h2 id="default-need-title">기본 여행 조건</h2>
        <p>여행지를 찾을 때 먼저 적용할 조건을 골라 주세요.</p>
        <div className="chip-row" role="radiogroup" aria-label="기본 여행 조건">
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
                <b>{item.result.지역} · {NEED_LABEL[item.request.needs]}</b>
                <span>
                  {dateLabel(item.request.date)} · {item.result.추천_관광지?.length ?? 0}곳 보기
                  <span aria-hidden="true">→</span>
                </span>
              </button>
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
            아직 저장한 여행이 없어요. 결과 화면의 저장 버튼을 누르면 여기에 모아볼 수 있어요.
          </p>
        )}
      </section>

      <section className="settings-card app-settings" aria-labelledby="app-settings-title">
        <h2 id="app-settings-title">앱 설정</h2>
        <div className="settings-row">
          <span>앱 언어</span>
          <b>한국어</b>
        </div>
        <p>다국어 서비스는 번역 검수 후 순서대로 지원할 예정이에요.</p>
      </section>
    </section>
  );
}
