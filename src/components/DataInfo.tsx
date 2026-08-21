import { NEED_LABEL, NEEDS_OPTIONS, type Need } from "../types";

const SOURCES = [
  {
    name: "한국관광공사 무장애 여행정보",
    detail: "관광지와 음식점의 경사로, 엘리베이터, 장애인 화장실",
  },
  {
    name: "행정안전부 공중화장실 표준데이터",
    detail: "기저귀교환대를 갖춘 화장실 위치",
  },
  {
    name: "전국 교통약자 이동지원센터 표준데이터",
    detail: "장애인콜택시 신청 전화, 운영 정보, 운행 지역",
  },
  {
    name: "보건복지부 수유시설 정보",
    detail: "수유실 위치와 이용 조건",
  },
  {
    name: "기상청 단기예보",
    detail: "방문일의 하늘 상태, 기온, 강수확률",
  },
  {
    name: "카카오맵",
    detail: "장소 검색, 좌표 확인, 이동 거리와 소요 시간",
  },
];

interface Props {
  need: Need;
  onChooseNeed: (need: Need) => void;
  onOpenCheck: () => void;
  onReport: () => void;
}

export default function DataInfo({
  need,
  onChooseNeed,
  onOpenCheck,
  onReport,
}: Props) {
  return (
    <section className="data-page">
      <p className="kicker">MY SETTINGS</p>
      <h1>내 정보와 설정</h1>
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
        <button type="button" className="outline-button" onClick={onOpenCheck}>
          여행지 알아보기
        </button>
      </section>

      <h2>데이터와 운영 원칙</h2>
      <p className="data-lead">
        클리어루트는 공공기관이 공개한 자료로 정보를 보여줘요. 확인 안 된
        건 정보 없음으로 적어요. 저희가 임의로 채우지 않아요.
      </p>

      <h2>사용하는 공공데이터</h2>
      <ul className="source-list">
        {SOURCES.map((source) => (
          <li key={source.name}>
            <b>{source.name}</b>
            <span>{source.detail}</span>
          </li>
        ))}
      </ul>

      <h2>정보를 다루는 방식</h2>
      <p>
        공공데이터가 갱신되는 시기에 따라 실제와 다를 수 있어요. 운영 시간과
        휴관일은 가시기 전에 시설에 직접 물어보세요. 장애인콜택시는 지역마다
        신청 방법이 달라요. 표시된 번호로 미리 전화해 보세요.
      </p>

      <h2>제보와 검수</h2>
      <p>
        보내주신 제보는 저희가 확인한 뒤에만 반영해요. 그전까지는 다른
        사람에게 보이지 않아요. 로그인이나 연락처는 받지 않고 접수 번호만
        드려요.
      </p>
      <button type="button" className="outline-button" onClick={onReport}>
        제보하기
      </button>

      <h2>이용 요금</h2>
      <p>
        기본 기능은 모두 무료예요. 저장과 알림 같은 편의 기능은 다음 업데이트에
        넣을 예정이에요.
      </p>

      <p className="data-foot">
        문의는 앱인토스 콘솔에 등록된 고객문의 이메일로 보내주세요.
        <br />
        클리어루트 · 장벽 없는 여행 도우미 · AbleLabs
      </p>
    </section>
  );
}
