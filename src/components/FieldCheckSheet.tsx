import { useEffect, useState } from "react";
import { loadReportProgram, submitFieldCheck } from "../lib/api";
import {
  MEASURE_GROUPS,
  MEASURE_ITEMS,
  type MeasureItem,
} from "../lib/measurements";
import { moveRadio } from "../lib/a11y";
import { addMyReport } from "../lib/storage";
import type { FieldCheckReceipt, Place, ReportProgram } from "../types";
import PhotoPicker from "./PhotoPicker";
import Sheet from "./Sheet";

interface Props {
  place: Place;
  today: string;
  token?: string;
  /** 시설 관리 페이지에서 들어온 경우. 확인한 사람을 시설로 먼저 골라 둔다. */
  byFacility?: boolean;
  onClose: () => void;
}

type Values = Record<string, string | boolean>;

export default function FieldCheckSheet({
  place,
  today,
  token,
  byFacility = false,
  onClose,
}: Props) {
  const [contributor, setContributor] = useState<"visitor" | "facility">(
    byFacility ? "facility" : "visitor",
  );
  const [checkedOn, setCheckedOn] = useState(today);
  const [values, setValues] = useState<Values>({});
  const [showAll, setShowAll] = useState(false);
  const [note, setNote] = useState("");
  const [photos, setPhotos] = useState<File[]>([]);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState("");
  const [program, setProgram] = useState<ReportProgram | null>(null);
  useEffect(() => {
    let open = true;
    void loadReportProgram().then((found) => {
      if (open) setProgram(found);
    });
    return () => {
      open = false;
    };
  }, []);
  const reward =
    contributor === "visitor" && place.콘텐츠ID && program?.rewardWon
      ? program
      : null;
  const [receipt, setReceipt] = useState<FieldCheckReceipt | null>(null);

  function setValue(key: string, value: string | boolean | undefined) {
    setValues((prev) => {
      const next = { ...prev };
      if (value === undefined || value === "") delete next[key];
      else next[key] = value;
      return next;
    });
  }

  async function send(event: React.FormEvent) {
    event.preventDefault();
    const measurements: Record<string, number | boolean> = {};
    for (const item of MEASURE_ITEMS) {
      const value = values[item.key];
      if (value === undefined) continue;
      if (typeof value === "boolean") {
        measurements[item.key] = value;
        continue;
      }
      const number = Number(value);
      if (
        !Number.isFinite(number) ||
        number < (item.min ?? 0) ||
        number > (item.max ?? 0)
      ) {
        setError(
          `${item.label}은(는) ${item.min}~${item.max}${item.unit} 사이로 적어 주세요.`,
        );
        return;
      }
      measurements[item.key] = number;
    }
    if (!Object.keys(measurements).length) {
      setError("직접 확인한 항목을 하나 이상 적어 주세요.");
      return;
    }

    setSending(true);
    setError("");
    try {
      const saved = await submitFieldCheck(
        {
          placeName: place.이름,
          address: place.주소 ?? "",
          contentId: place.콘텐츠ID ?? "",
          contributor,
          checkedOn,
          measurements,
          note,
        },
        photos,
        token,
      );
      addMyReport({ receiptNo: saved.receiptNo, placeName: place.이름 });
      setReceipt(saved);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "보내지 못했어요.");
    } finally {
      setSending(false);
    }
  }

  const row = (item: MeasureItem) => {
    const id = `measure-${item.key}`;
    const value = values[item.key];
    if (item.type === "number") {
      return (
        <div className="measure-row" key={item.key}>
          <label htmlFor={id}>
            <b>{item.label}</b>
            <span>{item.how}</span>
          </label>
          <span className="measure-input">
            <input
              id={id}
              type="number"
              inputMode="decimal"
              step="0.1"
              min={item.min}
              max={item.max}
              placeholder="모름"
              value={typeof value === "string" ? value : ""}
              onChange={(event) => setValue(item.key, event.target.value)}
            />
            {item.unit}
          </span>
        </div>
      );
    }
    return (
      <div className="measure-row" key={item.key}>
        <div id={id}>
          <b>{item.label}</b>
          <span>{item.how}</span>
        </div>
        <div className="measure-choice" role="radiogroup" aria-labelledby={id} onKeyDown={moveRadio}>
          {(
            [
              [true, "있음"],
              [false, "없음"],
              [undefined, "모름"],
            ] as const
          ).map(([option, label]) => (
            <button
              key={label}
              type="button"
              role="radio"
              aria-checked={value === option}
              className={value === option ? "chip chosen" : "chip"}
              onClick={() => setValue(item.key, option)}
            >
              {label}
            </button>
          ))}
        </div>
      </div>
    );
  };

  return (
    <Sheet
      labelledBy="field-check-heading"
      closeLabel="직접 잰 정보 닫기"
      onClose={onClose}
    >
      {receipt ? (
        <div className="report-done">
          <h2 id="field-check-heading">잘 받았어요</h2>
          <p>
            {place.이름}에서 확인한 {receipt.itemCount}개 항목을 저장했어요.
            사진과 값을 확인한 뒤 다른 분들에게 보여드려요.
          </p>
          <div className="receipt-box">
            <span>접수 번호</span>
            <b>{receipt.receiptNo}</b>
          </div>
          <p>확인이 끝났는지는 내 정보의 "내가 보낸 제보"에서 볼 수 있어요.</p>
          <button type="button" className="main-cta" onClick={onClose}>
            확인 <span aria-hidden="true">→</span>
          </button>
        </div>
      ) : (
        <form onSubmit={send} noValidate>
          <h2 id="field-check-heading">직접 잰 정보 보내기</h2>
          <p className="sheet-lead">
            <b>{place.이름}</b>
            <br />
            아는 것만 적어 주세요. 모르는 항목은 비워 두면 돼요.
          </p>
          {reward && (
            <div className="reward-note">
              <b>검수를 통과하면 {reward.rewardWon.toLocaleString()}원</b>
              <p>
                아래 {MEASURE_ITEMS.filter((item) => item.core).length}가지를
                모두 확인하고, 줄자 눈금이 보이는 사진을 {reward.minPhotos}장
                이상 올려 주세요. 1층만 쓰는 곳은 엘리베이터를 비워도 돼요. 갈 수 있는 곳이든 아니든 금액은 같아요. 한
                곳에 {reward.perPlace}명까지, 한 달에 {reward.perMonth}건까지
                받을 수 있어요.
              </p>
            </div>
          )}

          <fieldset className="chip-field">
            <legend>누가 확인했나요?</legend>
            <div className="chip-row">
              {(
                [
                  ["visitor", "다녀온 사람"],
                  ["facility", "이곳 직원·운영자"],
                ] as const
              ).map(([id, label]) => (
                <button
                  key={id}
                  type="button"
                  aria-pressed={contributor === id}
                  className={contributor === id ? "chip chosen" : "chip"}
                  onClick={() => setContributor(id)}
                >
                  {label}
                </button>
              ))}
            </div>
            <p className="hint">누가 확인했는지 정보 옆에 함께 보여드려요.</p>
          </fieldset>

          <label className="field">
            확인한 날짜
            <input
              type="date"
              max={today}
              value={checkedOn}
              onChange={(event) => setCheckedOn(event.target.value)}
            />
          </label>

          {MEASURE_GROUPS.map((group) => {
            const items = MEASURE_ITEMS.filter(
              (item) => item.group === group && (showAll || item.core),
            );
            if (!items.length) return null;
            return (
              <fieldset className="measure-group" key={group}>
                <legend>{group}</legend>
                {items.map(row)}
              </fieldset>
            );
          })}
          <button
            type="button"
            className="outline-button measure-more"
            aria-expanded={showAll}
            onClick={() => setShowAll((open) => !open)}
          >
            {showAll
              ? "꼭 필요한 항목만 보기"
              : `더 자세히 적기 (전체 ${MEASURE_ITEMS.length}개)`}
          </button>

          <PhotoPicker
            photos={photos}
            onChange={setPhotos}
            onError={setError}
          />

          <label className="field">
            더 하실 말씀 (선택)
            <textarea
              value={note}
              onChange={(event) => setNote(event.target.value)}
              placeholder="예: 정문 오른쪽 벨을 누르면 이동식 경사로를 가져다줘요."
              maxLength={300}
              rows={3}
            />
          </label>

          {error && (
            <p className="notice error" role="alert">
              {error}
            </p>
          )}
          <button className="main-cta" disabled={sending}>
            {sending ? "보내는 중이에요" : "보내기"}
            <span aria-hidden="true">→</span>
          </button>
          <p className="hint center">확인 전까지는 다른 사람에게 안 보여요.</p>
        </form>
      )}
    </Sheet>
  );
}
