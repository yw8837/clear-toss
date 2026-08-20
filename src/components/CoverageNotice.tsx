import type { Coverage } from "../types";

interface Props {
  coverage: Coverage;
  region: string;
  onReport: () => void;
  onRetry?: () => void;
}

const COPY: Record<
  Coverage,
  { title: string; body: string; extra?: string } | null
> = {
  ok: null,
  partial: {
    title: "확인된 곳이 아직 적어요",
    body: "이 지역은 공공데이터에 등록된 무장애 정보가 많지 않아요. 확인된 곳만 보여드리고, 확인되지 않은 항목은 정보 없음으로 표시했어요.",
    extra: "다녀오신 곳이 있다면 알려주세요. 확인 후 지도에 반영해요.",
  },
  empty: {
    title: "아직 등록된 장소가 없어요",
    body: "이 지역은 공공데이터에 무장애 시설 정보가 등록되어 있지 않아요. 클리어루트는 확인되지 않은 정보를 지어내지 않아요.",
    extra:
      "아래 이동지원과 날씨 정보는 그대로 확인할 수 있어요. 직접 다녀오셨다면 사진으로 알려주세요.",
  },
  not_found: {
    title: "이 이름으로는 찾지 못했어요",
    body: "지명이나 시·군·구 이름으로 다시 입력해 주세요. 예를 들어 강릉, 해운대, 서귀포처럼 입력하면 잘 찾아요.",
  },
};

export default function CoverageNotice({
  coverage,
  region,
  onReport,
  onRetry,
}: Props) {
  const copy = COPY[coverage];
  if (!copy) return null;

  return (
    <section className={`coverage-notice ${coverage}`} aria-live="polite">
      <span className="coverage-mark" aria-hidden="true">
        {coverage === "not_found" ? "?" : "!"}
      </span>
      <h3>{copy.title}</h3>
      <p>{copy.body}</p>
      {copy.extra && <p className="coverage-extra">{copy.extra}</p>}
      <div className="coverage-actions">
        {coverage === "not_found" ? (
          <button type="button" className="outline-button" onClick={onRetry}>
            다시 입력하기
          </button>
        ) : (
          <button type="button" className="outline-button" onClick={onReport}>
            {region ? `${region} 정보 알려주기` : "무장애 정보 알려주기"}
          </button>
        )}
      </div>
    </section>
  );
}
