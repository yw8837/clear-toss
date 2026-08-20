import {
  DETAIL_KEYWORDS,
  type DetailOption,
  type Place,
} from "../types";

/** 한 장소가 선택한 세부 조건을 몇 개 만족하는지 센다. */
export function matchedDetails(
  place: Place,
  details: DetailOption[],
): DetailOption[] {
  if (!details.length) return [];
  const text = [...(place.접근성 ?? []), ...(place.안심포인트 ?? [])]
    .join(" ")
    .toLowerCase();
  return details.filter((detail) =>
    DETAIL_KEYWORDS[detail].some((word) => text.includes(word.toLowerCase())),
  );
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
 * 2) 그 다음은 고른 세부 시설을 많이 만족하는 곳
 * 3) 나머지는 서버가 준 순서(거리순)를 유지
 */
export function sortByDetails(
  places: Place[],
  details: DetailOption[],
  query = "",
): Array<{ place: Place; matched: DetailOption[] }> {
  const rows = places.map((place) => ({
    place,
    matched: matchedDetails(place, details),
  }));

  const hasQuery = query.trim().length >= 2;
  if (!details.length && !hasQuery) return rows;

  return rows
    .map((row, index) => ({
      row,
      index,
      pinned: hasQuery && isRequestedPlace(row.place, query) ? 1 : 0,
    }))
    .sort((a, b) => {
      if (a.pinned !== b.pinned) return b.pinned - a.pinned;
      const diff = b.row.matched.length - a.row.matched.length;
      return diff !== 0 ? diff : a.index - b.index;
    })
    .map((entry) => entry.row);
}
