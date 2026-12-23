import { legalUrl } from "../lib/api";
import { APP_NAME, hasTossAccount } from "../lib/platform";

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
  onReport: () => void;
}

export default function DataSources({ onReport }: Props) {
  return (
    <section className="data-page sources-page">
      <p className="kicker">DATA &amp; POLICY</p>
      <h1>데이터 출처와 운영 원칙</h1>
      <p className="data-lead">
        공공기관이 공개한 자료와 직접 잰 값으로 정보를 보여줘요. 확인 안 된 건
        정보 없음으로 적어요. 저희가 임의로 채우지 않아요.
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
        보내주신 제보는 저희가 확인한 뒤에만 반영해요. 그전까지는 다른 사람에게
        보이지 않아요. 로그인이나 연락처는 받지 않고 접수 번호만 드려요.
      </p>
      <button type="button" className="outline-button" onClick={onReport}>
        제보하기
      </button>

      <p className="data-foot">
        {hasTossAccount ? (
          "문의는 앱인토스 콘솔에 등록된 고객문의 이메일로 보내주세요."
        ) : (
          <>
            문의처와 운영자 정보는 <a href={legalUrl("terms")}>이용약관</a>과{" "}
            <a href={legalUrl("privacy")}>개인정보 처리방침</a>에 있어요.
          </>
        )}
        <br />
        {APP_NAME} · 장벽 없는 여행 도우미 ·{" "}
        {hasTossAccount ? "AbleLabs" : "열매스튜디오"}
      </p>
    </section>
  );
}
