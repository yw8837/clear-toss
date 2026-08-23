import type { Coverage } from "../types";

interface Props {
  coverage: Coverage;
  region: string;
  place?: string;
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
    body: "이 동네는 공공데이터에 올라온 정보가 아직 많지 않아요. 아래에 비슷한 조건의 근처 관광지를 함께 보여드려요.",
    extra: "다녀오신 곳이 있다면 알려주세요. 확인하고 반영할게요.",
  },
  empty: {
    title: "아직 등록된 장소가 없어요",
    body: "이 동네는 공공데이터에 무장애 시설 정보가 아직 없어요. 없는 정보를 지어내지는 않을게요.",
    extra:
      "이동지원과 날씨는 아래에서 볼 수 있어요. 직접 다녀오셨다면 사진으로 알려주세요.",
  },
  not_found: {
    title: "이 이름으로는 찾지 못했어요",
    body: "강릉, 해운대처럼 지역 이름으로 넣어보세요.",
  },
};

export default function CoverageNotice({
  coverage,
  region,
  place,
  onReport,
  onRetry,
}: Props) {
  const copy = COPY[coverage];
  if (!copy) return null;

  // 입력한 장소 정보가 없을 때, 근처 지역 정보로 이어진다는 흐름을 안내한다.
  const showBridge =
    (coverage === "partial" || coverage === "empty") && !!place && !!region;
  const bridge = showBridge
    ? place === region
      ? `대신 근처 비슷한 시설의 관광지를 ${region}의 정보로 이어서 보여드려요.`
      : `${place}의 정보는 아직 없어요. 대신 근처 비슷한 시설의 관광지를 ${region}의 정보로 이어서 보여드려요.`
    : "";

  return (
    <section className={`coverage-notice ${coverage}`} aria-live="polite">
      <span className="coverage-mark" aria-hidden="true">
        {coverage === "not_found" ? "?" : "!"}
      </span>
      <h3>{copy.title}</h3>
      <p>{copy.body}</p>
      {bridge && <p className="coverage-bridge">{bridge}</p>}
      {copy.extra && <p className="coverage-extra">{copy.extra}</p>}
      <div className="coverage-actions">
        {coverage === "not_found" ? (
          <button type="button" className="outline-button" onClick={onRetry}>
            다시 입력하기
          </button>
        ) : (
          <button type="button" className="outline-button" onClick={onReport}>
            {region ? `${region} 정보 알려주기` : "직접 알려주기"}
          </button>
        )}
      </div>
    </section>
  );
}
