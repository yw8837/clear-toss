import { FIT_RANGE, type FitProfile } from "../lib/fit";

interface Props {
  profile: FitProfile;
  onChange: (profile: FitProfile) => void;
}

const NUMBERS = [
  {
    key: "widthCm",
    label: "휠체어나 유모차 폭",
    help: "바퀴와 손잡이까지 가장 넓은 곳을 재요.",
    placeholder: "예: 65",
  },
  {
    key: "maxStepCm",
    label: "넘을 수 있는 턱",
    help: "도움 없이 넘는 높이예요. 전혀 못 넘으면 0을 적어요.",
    placeholder: "예: 2",
  },
  {
    key: "seatHeightCm",
    label: "휠체어 앉는 면 높이",
    help: "숙소 침대 높이와 비교할 때만 써요.",
    placeholder: "예: 50",
  },
] as const;

const TOGGLES = [
  { key: "needToilet", label: "장애인 화장실이 꼭 필요해요" },
  { key: "needElevator", label: "엘리베이터가 꼭 필요해요" },
] as const;

export default function FitProfileEditor({ profile, onChange }: Props) {
  return (
    <div className="fit-editor">
      {NUMBERS.map(({ key, label, help, placeholder }) => {
        const [min, max] = FIT_RANGE[key];
        const value = profile[key];
        const outside = value !== null && (value < min || value > max);
        return (
          <div className="measure-row" key={key}>
            <label htmlFor={`fit-${key}`}>
              <b>{label}</b>
              <span>{help}</span>
            </label>
            <span className="measure-input">
              <input
                id={`fit-${key}`}
                type="number"
                inputMode="decimal"
                min={min}
                max={max}
                step="0.5"
                value={value ?? ""}
                placeholder={placeholder}
                aria-invalid={outside}
                onChange={(event) =>
                  onChange({
                    ...profile,
                    [key]:
                      event.target.value === ""
                        ? null
                        : Number(event.target.value),
                  })
                }
              />
              cm
            </span>
            {outside && (
              <p className="location-error" role="alert">
                {min}~{max}cm 사이로 적어 주세요.
              </p>
            )}
          </div>
        );
      })}
      <div className="chip-row">
        {TOGGLES.map(({ key, label }) => (
          <button
            key={key}
            type="button"
            className={profile[key] ? "chip chosen" : "chip"}
            aria-pressed={profile[key]}
            onClick={() => onChange({ ...profile, [key]: !profile[key] })}
          >
            {label}
          </button>
        ))}
      </div>
      <p className="hint">
        적은 값은 이 기기에만 저장하고 서버로 보내지 않아요.
      </p>
    </div>
  );
}
