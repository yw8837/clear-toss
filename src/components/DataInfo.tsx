const SOURCES = [
  {
    name: "한국관광공사 무장애 여행정보",
    detail: "관광지·음식점·숙박의 경사로, 엘리베이터, 장애인 화장실 등 접근성 항목",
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
  onReport: () => void;
}

export default function DataInfo({ onReport }: Props) {
  return (
    <section className="data-page">
      <p className="kicker">DATA &amp; POLICY</p>
      <h1>데이터와 운영 원칙</h1>
      <p className="data-lead">
        클리어루트는 공공기관이 공개한 데이터를 바탕으로 정보를 보여줘요.
        확인되지 않은 항목은 정보 없음으로 표시하고, 임의로 채워 넣지 않아요.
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
        시설 정보는 공공데이터가 갱신되는 시점에 따라 실제와 다를 수 있어요.
        운영 시간이나 휴관일은 방문 전에 해당 시설에 다시 확인해 주세요.
        장애인콜택시는 지역마다 신청 방법과 운영 시간이 달라서, 표시된 전화로
        미리 확인하시면 도움이 돼요.
      </p>

      <h2>제보와 검수</h2>
      <p>
        사용자가 보내주신 제보는 담당자가 확인한 뒤에만 반영해요. 확인 전에는
        다른 사용자에게 보이지 않아요. 제보에는 로그인이나 연락처가 필요하지
        않고, 접수 번호만 발급해요.
      </p>
      <button type="button" className="outline-button" onClick={onReport}>
        무장애 정보 제보하기
      </button>

      <h2>광고와 유료 기능</h2>
      <p>
        기본 기능은 무료로 제공하고, 화면에는 앱인토스 공식 광고만 표시해요.
        광고는 접근성 정보를 가리지 않는 위치에만 배치해요. 유료 기능은 광고
        제거와 편의 기능을 담아 이후 업데이트에서 제공할 예정이에요.
      </p>

      <p className="data-foot">
        문의는 앱인토스 콘솔에 등록된 고객문의 이메일로 보내주세요.
        <br />
        클리어루트 · 장벽 없는 여행 도우미 · AbleLabs
      </p>
    </section>
  );
}
