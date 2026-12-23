import {
  DETAIL_KEYWORDS,
  type DetailOption,
  type Place,
} from "../types";

/**
 * 사용자가 붙여 쓴 장소명을 읽기 좋게 띄운다.
 * 예: "해운대해수욕장" → "해운대 해수욕장".
 * 흔한 장소 접미어를 앞말과 분리한다. 이미 띄어쓰기가 있으면 그대로 둔다.
 */
const PLACE_SUFFIXES = [
  "해수욕장",
  "해변",
  "국립공원",
  "공원",
  "전통시장",
  "시장",
  "박물관",
  "미술관",
  "과학관",
  "전망대",
  "터미널",
  "기차역",
  "케이블카",
  "온천",
  "폭포",
  "계곡",
  "저수지",
  "유원지",
  "휴양림",
  "수목원",
  "식물원",
  "동물원",
  "아쿠아리움",
  "테마파크",
  "놀이공원",
  "리조트",
  "관광단지",
  "관광특구",
  "문화마을",
  "벽화마을",
  "한옥마을",
  "성당",
  "대성당",
  "향교",
];

export function spacePlaceName(raw: string): string {
  const value = (raw ?? "").trim();
  if (!value || /\s/.test(value)) return value;
  for (const suffix of PLACE_SUFFIXES) {
    if (value.length > suffix.length && value.endsWith(suffix)) {
      const head = value.slice(0, value.length - suffix.length);
      if (head.length >= 2) return `${head} ${suffix}`;
    }
  }
  return value;
}

const DETAIL_MEASURE: Record<DetailOption, string> = {
  경사로: "entrance_ramp",
  엘리베이터: "elevator",
  "장애인 화장실": "toilet_accessible",
  "장애인 주차": "parking_accessible",
  수유실: "nursing_room",
  기저귀교환대: "diaper_table",
  점자블록: "tactile_paving",
  "휠체어 대여": "wheelchair_rental",
};

/** 한 장소가 선택한 세부 조건을 몇 개 만족하는지 센다. */
export function matchedDetails(
  place: Place,
  details: DetailOption[],
): DetailOption[] {
  if (!details.length) return [];
  const measured = place.실측 ?? {};
  const text = [...(place.접근성 ?? []), ...(place.안심포인트 ?? [])]
    .join(" ")
    .toLowerCase();
  return details.filter((detail) => {
    // 현장에서 확인한 값이 있으면 공공데이터 문장보다 먼저 믿는다.
    const checked = measured[DETAIL_MEASURE[detail]];
    if (checked) return checked.값 === true && checked.확인정도 !== "conflict";
    return DETAIL_KEYWORDS[detail].some((word) => text.includes(word.toLowerCase()));
  });
}

/** 비교를 위해 공백과 기호를 지운다. */
function normalize(value: string) {
  return value.replace(/[\s·,()[\]-]/g, "").toLowerCase();
}

/**
 * 사용자가 입력한 곳과 같은 장소인지 판단한다.
 * "국립중앙박물관"을 입력했으면 그 장소가 결과 맨 위에 있어야 한다.
 */
function isRequestedPlace(place: Place, query: string) {
  const q = normalize(query);
  if (q.length < 2) return false;
  const name = normalize(place.이름 ?? "");
  if (!name) return false;
  return name === q || name.includes(q) || q.includes(name);
}

/**
 * 세부 조건은 결과를 지우는 필터가 아니라 우선순위 기준으로 쓴다.
 * 조건을 하나도 만족하지 않는 곳도 목록에는 남겨 빈 화면을 막는다.
 *
 * 순서 규칙은 다음과 같다.
 * 1) 사용자가 직접 입력한 목적지가 언제나 맨 위
 * 2) 내 조건을 적었다면 안 맞는 곳은 아래로
 * 3) 그 다음은 고른 세부 시설을 많이 만족하는 곳
 * 4) 나머지는 서버가 준 순서(거리순)를 유지
 */
export function sortByDetails(
  places: Place[],
  details: DetailOption[],
  query = "",
  rank?: (place: Place) => number,
): Array<{ place: Place; matched: DetailOption[] }> {
  const rows = places.map((place) => ({
    place,
    matched: matchedDetails(place, details),
  }));

  const hasQuery = query.trim().length >= 2;
  if (!details.length && !hasQuery && !rank) return rows;

  return rows
    .map((row, index) => ({
      row,
      index,
      fit: rank ? rank(row.place) : 0,
      pinned: hasQuery && isRequestedPlace(row.place, query) ? 1 : 0,
    }))
    .sort((a, b) => {
      if (a.pinned !== b.pinned) return b.pinned - a.pinned;
      if (a.fit !== b.fit) return a.fit - b.fit;
      const diff = b.row.matched.length - a.row.matched.length;
      return diff !== 0 ? diff : a.index - b.index;
    })
    .map((entry) => entry.row);
}
