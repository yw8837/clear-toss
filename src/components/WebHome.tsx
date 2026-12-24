/** 웹 첫 화면. 토스 앱의 첫 화면은 App.tsx에 그대로 둔다. */
import { APP_NAME } from "../lib/platform";

interface Props {
  onFind: () => void;
  onReport: () => void;
}

const SHOWN = [
  ["입구", "턱 높이, 문 폭, 경사로"],
  ["화장실", "장애인 화장실이 있는지, 문 폭"],
  ["숙소", "객실 문 폭, 침대 높이"],
  ["이동", "그 지역 장애인콜택시 전화번호"],
];

/** 1cm를 1.4로 그린 입구. 문 폭 90, 휠체어 폭 65, 턱 2. */
function Doorway() {
  return (
    <figure className="doorway">
      <svg
        viewBox="0 0 340 246"
        role="img"
        aria-label="문 폭 90센티미터, 턱 2센티미터인 입구 앞에 폭 65센티미터 휠체어가 있는 그림"
      >
        <g fill="none" stroke="#191f28" strokeWidth="2">
          <path d="M8 203H107M233 203H332" />
          <path d="M107 203V40M233 203V40M97 203V40M243 203V40M97 40H243" />
          <path d="M107 200H233V203H107Z" fill="#191f28" stroke="none" />
          <path d="M107 32V16M233 32V16M107 24H233" stroke="#1b64da" />
          <path
            d="M124.5 208V228M215.5 208V228M124.5 218H215.5"
            stroke="#1b64da"
          />
          <path d="M243 201.5H262" stroke="#1b64da" />
        </g>
        <g fill="none" stroke="#191f28" strokeWidth="3" strokeLinecap="round">
          <rect x="125" y="126" width="9" height="75" rx="4.5" />
          <rect x="206" y="126" width="9" height="75" rx="4.5" />
          <path d="M143 88V160H197V88M143 98H197V130H143M137 130H143M197 130H203" />
          <path d="M150 160V188H164M190 160V188H176" />
        </g>
        <g fill="#191f28" fontSize="16" fontWeight="600">
          <text x="170" y="12" textAnchor="middle">
            문 폭 90cm
          </text>
          <text x="170" y="243" textAnchor="middle">
            휠체어 폭 65cm
          </text>
          <text x="266" y="194">
            턱 2cm
          </text>
        </g>
      </svg>
      <figcaption>
        숫자는 예시예요. 폭을 적어 두면 장소마다 이렇게 비교해 드려요.
      </figcaption>
    </figure>
  );
}

export default function WebHome({ onFind, onReport }: Props) {
  return (
    <div className="web-home">
      <p className="web-brand">
        <b>{APP_NAME}</b>
        <a href="/en/region" lang="en">
          English
        </a>
      </p>
      <h1>입구 턱이 몇 cm인지 알고 출발하세요</h1>
      <p>
        여행지에서 줄자로 잰 턱 높이와 문 폭을 보여 드려요. 휠체어 폭을 적으면
        들어갈 수 있는 곳인지 비교할 수 있어요.
      </p>
      <button type="button" className="main-cta" onClick={onFind}>
        여행지 찾기
      </button>
      <Doorway />

      <h2>장소마다 볼 수 있는 정보</h2>
      <dl>
        {SHOWN.map(([place, items]) => (
          <div key={place}>
            <dt>{place}</dt>
            <dd>{items}</dd>
          </div>
        ))}
      </dl>
      <p>
        직접 잰 곳은 아직 많지 않아요. 재지 않은 곳은 한국관광공사 자료를 보여
        드리고, 자료에도 없으면 모름으로 적어요.
      </p>

      <h2>다녀온 곳을 알려 주세요</h2>
      <p>문 폭과 턱을 재서 보내 주시면 확인한 뒤 공개해요.</p>
      <a className="outline-button" href="/report">
        재서 보낼 곳 고르기
      </a>
      <button type="button" className="outline-button" onClick={onReport}>
        틀린 정보 알려 주기
      </button>
    </div>
  );
}
