import { type FitResult, type FitState } from "../lib/fit";
import {
  confirmText,
  CONTRIBUTOR_LABEL,
  MEASURE_ITEMS,
  measuredText,
} from "../lib/measurements";
import type { Place } from "../types";

const FIT_COPY: Record<FitState, { symbol: string; text: string }> = {
  fit: { symbol: "✓", text: "적어 둔 조건에 맞아요" },
  tight: { symbol: "!", text: "갈 수 있지만 빠듯하거나 확인할 점이 있어요" },
  unfit: { symbol: "×", text: "안 맞는 조건이 있어요" },
  unknown: { symbol: "?", text: "아직 모르는 조건이 있어요" },
};
const ITEM_LABEL: Record<FitState, string> = {
  fit: "맞음",
  tight: "주의",
  unfit: "안 맞음",
  unknown: "모름",
};

/** 내 조건과의 비교. 결론만 말하지 않고 항목별 근거를 함께 보여준다. */
export function FitPanel({ result }: { result: FitResult }) {
  if (!result.items.length) return null;
  const copy = FIT_COPY[result.state];
  const known = result.items.filter((item) => !item.noInfo);
  const unknown = result.items.filter((item) => item.noInfo);
  return (
    <div
      className={`fit-panel ${result.state}`}
      role="group"
      aria-label="내 조건과 비교"
    >
      <p className="fit-verdict">
        <b aria-hidden="true">{copy.symbol}</b> {copy.text}
      </p>
      <ul>
        {known.map((item) => (
          <li key={item.label}>
            <span className={`fit-tag ${item.state}`}>
              {ITEM_LABEL[item.state]}
            </span>
            <span>
              <b>{item.label}</b> {item.reason}
            </span>
          </li>
        ))}
        {unknown.length > 0 && (
          <li>
            <span className="fit-tag unknown">{ITEM_LABEL.unknown}</span>
            <span>{unknown.map((item) => item.label).join(", ")}</span>
          </li>
        )}
      </ul>
    </div>
  );
}

/** 공공데이터의 주의 문장과 현장에서 잰 값. */
export function PlaceEvidence({ place }: { place: Place }) {
  const measured = MEASURE_ITEMS.flatMap((item) => {
    const value = place.실측?.[item.key];
    return value ? [{ item, value }] : [];
  });
  return (
    <>
      {!!place.주의사항?.length && (
        <div className="caution-list">
          <b>
            <span aria-hidden="true">!</span> 이용이 어려울 수 있어요
          </b>
          <ul>
            {place.주의사항.map((text) => (
              <li key={text}>{text}</li>
            ))}
          </ul>
        </div>
      )}
      {measured.length > 0 && (
        <details className="measured">
          <summary>
            현장에서 직접 잰 정보 {measured.length}개
            {place.실측_확인일 && (
              <span> · {place.실측_확인일.replace(/-/g, ". ")}.</span>
            )}
          </summary>
          <dl>
            {measured.map(({ item, value }) => (
              <div key={item.key}>
                <dt>{item.label}</dt>
                <dd>
                  {measuredText(item, value)}
                  <small>
                    {CONTRIBUTOR_LABEL[value.확인자]} ·{" "}
                    {value.확인일.replace(/-/g, ". ")}.
                    {confirmText(value) && ` · ${confirmText(value)}`}
                    {value.오래됨 ? " · 다시 확인 필요" : ""}
                  </small>
                </dd>
              </div>
            ))}
          </dl>
        </details>
      )}
    </>
  );
}
