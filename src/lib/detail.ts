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

/**
 * 세부 조건은 결과를 지우는 필터가 아니라 우선순위 기준으로 쓴다.
 * 조건을 하나도 만족하지 않는 곳도 목록에는 남겨 빈 화면을 막는다.
 */
export function sortByDetails(
  places: Place[],
  details: DetailOption[],
): Array<{ place: Place; matched: DetailOption[] }> {
  const rows = places.map((place) => ({
    place,
    matched: matchedDetails(place, details),
  }));
  if (!details.length) return rows;
  return rows
    .map((row, index) => ({ row, index }))
    .sort((a, b) => {
      const diff = b.row.matched.length - a.row.matched.length;
      return diff !== 0 ? diff : a.index - b.index;
    })
    .map((entry) => entry.row);
}
