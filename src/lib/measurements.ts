// 서버와 같은 파일을 읽어 화면과 검증 기준이 어긋나지 않게 한다.
import standard from "../../backend/app/measurement_standard.json";
import type { Contributor, MeasuredValue } from "../types";

export interface MeasureItem {
  key: string;
  group: string;
  label: string;
  type: "number" | "yesno";
  unit?: string;
  min?: number;
  max?: number;
  how: string;
  core: boolean;
}

export const MEASURE_ITEMS = standard.items as MeasureItem[];
export const MEASURE_GROUPS: string[] = standard.groups;

export const CONTRIBUTOR_LABEL: Record<Contributor, string> = {
  surveyor: "조사원",
  visitor: "방문자",
  facility: "시설 제공",
};

export function measuredText(item: MeasureItem, value: MeasuredValue): string {
  if (typeof value.값 === "boolean") return value.값 ? "있음" : "없음";
  return `${value.값}${item.unit ?? ""}`;
}
