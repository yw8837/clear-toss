import { useEffect, useRef, useState } from "react";
import {
  REPORT_PHOTO_LIMIT,
  REPORT_PHOTO_MAX_BYTES,
  searchReportLocations,
  submitReport,
  type ReportLocation,
} from "../lib/api";
import {
  FACILITY_OPTIONS,
  NEED_LABEL,
  NEEDS_OPTIONS,
  type Facility,
  type Need,
  type ReportReceipt,
} from "../types";

interface Props {
  defaultNeed?: Need;
  onClose: () => void;
}

const ACCEPTED = "image/jpeg,image/png,image/webp";

export default function ReportSheet({ defaultNeed, onClose }: Props) {
  const [placeName, setPlaceName] = useState("");
  const [address, setAddress] = useState("");
  const [locationQuery, setLocationQuery] = useState("");
  const [locationResults, setLocationResults] = useState<ReportLocation[]>([]);
  const [locationLoading, setLocationLoading] = useState(false);
  const [locationError, setLocationError] = useState("");
  const [needs, setNeeds] = useState<Need[]>(defaultNeed ? [defaultNeed] : []);
  const [facilities, setFacilities] = useState<Facility[]>([]);
  const [note, setNote] = useState("");
  const [photos, setPhotos] = useState<File[]>([]);
  const [previews, setPreviews] = useState<string[]>([]);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState("");
  const [receipt, setReceipt] = useState<ReportReceipt | null>(null);
  const dialogRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    const frame = window.requestAnimationFrame(() => {
      dialogRef.current?.focus();
    });

    function onKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") {
        event.preventDefault();
        onClose();
      }
    }
    document.addEventListener("keydown", onKeyDown);
    return () => {
      window.cancelAnimationFrame(frame);
      document.removeEventListener("keydown", onKeyDown);
      document.body.style.overflow = previousOverflow;
    };
  }, [onClose]);

  useEffect(() => {
    const urls = photos.map((photo) => URL.createObjectURL(photo));
    setPreviews(urls);
    return () => urls.forEach((url) => URL.revokeObjectURL(url));
  }, [photos]);

  function toggle<T>(list: T[], value: T, setter: (next: T[]) => void) {
    setter(
      list.includes(value)
        ? list.filter((item) => item !== value)
        : [...list, value],
    );
  }

  async function findLocation() {
    const query = locationQuery.trim();
    if (query.length < 2) {
      setLocationError("장소명 또는 주소를 두 글자 이상 입력해 주세요.");
      return;
    }
    setLocationLoading(true);
    setLocationError("");
    try {
      const results = await searchReportLocations(query);
      setLocationResults(results);
      if (!results.length) {
        setLocationError("찾은 장소가 없어요. 지역명을 함께 넣어 다시 찾아보세요.");
      }
    } catch (e) {
      setLocationResults([]);
      setLocationError(
        e instanceof Error ? e.message : "지금은 지도 검색을 사용할 수 없어요.",
      );
    } finally {
      setLocationLoading(false);
    }
  }

  function chooseLocation(location: ReportLocation) {
    setPlaceName(location.name);
    setAddress(location.address);
    setLocationQuery("");
    setLocationResults([]);
    setLocationError("");
  }

  function pickPhotos(event: React.ChangeEvent<HTMLInputElement>) {
    const picked = Array.from(event.target.files ?? []);
    event.target.value = "";
    if (!picked.length) return;

    const tooBig = picked.find((file) => file.size > REPORT_PHOTO_MAX_BYTES);
    if (tooBig) {
      setError("사진 한 장은 5MB 이하여야 해요.");
      return;
    }
    setError("");
    setPhotos((prev) => [...prev, ...picked].slice(0, REPORT_PHOTO_LIMIT));
  }

  async function send(event: React.FormEvent) {
    event.preventDefault();
    if (!placeName.trim()) return setError("장소 이름을 입력해 주세요.");
    if (!address.trim()) return setError("주소 또는 지역을 입력해 주세요.");
    if (!needs.length) return setError("어떤 조건에 도움이 되는지 골라 주세요.");
    if (!facilities.length)
      return setError("직접 확인한 시설을 하나 이상 골라 주세요.");

    setSending(true);
    setError("");
    try {
      const result = await submitReport(
        { placeName, address, needs, facilities, note },
        photos,
      );
      setReceipt(result);
    } catch (e) {
      setError(e instanceof Error ? e.message : "제보를 보내지 못했어요.");
    } finally {
      setSending(false);
    }
  }

  return (
    <div className="sheet-backdrop" role="presentation" onClick={onClose}>
      <div
        className="report-sheet"
        role="dialog"
        aria-modal="true"
        aria-labelledby="report-heading"
        ref={dialogRef}
        tabIndex={-1}
        onClick={(event) => event.stopPropagation()}
      >
        <div className="sheet-handle" />
        <button
          type="button"
          className="sheet-close"
          onClick={onClose}
          aria-label="제보 닫기"
        >
          닫기
        </button>

        {receipt ? (
          <div className="report-done">
            <p className="kicker">REPORT RECEIVED</p>
            <h2 id="report-heading">제보를 받았어요</h2>
            <p>
              보내주신 정보는 저희가 확인한 뒤 반영해요. 보통 3일에서 7일
              걸려요.
            </p>
            <div className="receipt-box">
              <span>접수 번호</span>
              <b>{receipt.receiptNo}</b>
            </div>
            <p className="hint">
              사진 {receipt.photosSubmitted}장도 같이 받았어요. 문의하실 때 접수
              번호를 알려주세요.
            </p>
            <button type="button" className="main-cta" onClick={onClose}>
              확인 <span aria-hidden="true">→</span>
            </button>
          </div>
        ) : (
          <form onSubmit={send}>
            <p className="kicker">REPORT</p>
            <h2 id="report-heading">
              직접 보신 걸
              <br />
              알려주세요
            </h2>
            <p className="sheet-lead">
              경사로나 엘리베이터를 직접 보셨다면 사진으로 보내주세요.
              확인하고 반영할게요.
            </p>

            <label className="field">
              장소 이름
              <input
                value={placeName}
                onChange={(event) => setPlaceName(event.target.value)}
                placeholder="예: 강릉 솔향수목원"
                maxLength={80}
              />
            </label>
            <label className="field">
              주소 또는 지역
              <input
                value={address}
                onChange={(event) => setAddress(event.target.value)}
                placeholder="예: 강원 강릉시 구정면"
                autoComplete="street-address"
                maxLength={160}
              />
            </label>
            <p className="field-help">
              정확한 주소를 몰라도 시·군·구나 동네 이름만 적어도 됩니다.
            </p>

            <section className="location-finder" aria-labelledby="location-search-title">
              <h3 id="location-search-title">지도에서 장소 찾기</h3>
              <p>장소를 검색해 고르면 이름과 주소가 입력됩니다.</p>
              <div className="location-search-row">
                <input
                  value={locationQuery}
                  onChange={(event) => setLocationQuery(event.target.value)}
                  onKeyDown={(event) => {
                    if (event.key === "Enter") {
                      event.preventDefault();
                      void findLocation();
                    }
                  }}
                  placeholder="예: 국립중앙박물관, 부산역"
                  aria-label="지도에서 찾을 장소 또는 주소"
                  maxLength={80}
                />
                <button
                  type="button"
                  className="location-search-button"
                  onClick={() => void findLocation()}
                  disabled={locationLoading}
                >
                  {locationLoading ? "찾는 중" : "찾기"}
                </button>
              </div>
              {locationError && <p className="location-error" role="alert">{locationError}</p>}
              {locationResults.length > 0 && (
                <ul className="location-results" aria-label="지도 검색 결과">
                  {locationResults.map((location) => (
                    <li key={`${location.name}-${location.x}-${location.y}`}>
                      <button type="button" onClick={() => chooseLocation(location)}>
                        <b>{location.name}</b>
                        <span>{location.address}</span>
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </section>

            <fieldset className="chip-field">
              <legend>누구에게 도움이 되나요?</legend>
              <div className="chip-row">
                {NEEDS_OPTIONS.map((need) => (
                  <button
                    key={need}
                    type="button"
                    className={needs.includes(need) ? "chip chosen" : "chip"}
                    aria-pressed={needs.includes(need)}
                    onClick={() => toggle(needs, need, setNeeds)}
                  >
                    {NEED_LABEL[need]}
                  </button>
                ))}
              </div>
            </fieldset>

            <fieldset className="chip-field">
              <legend>직접 보신 시설</legend>
              <div className="chip-row">
                {FACILITY_OPTIONS.map((facility) => (
                  <button
                    key={facility}
                    type="button"
                    className={
                      facilities.includes(facility) ? "chip chosen" : "chip"
                    }
                    aria-pressed={facilities.includes(facility)}
                    onClick={() => toggle(facilities, facility, setFacilities)}
                  >
                    {facility}
                  </button>
                ))}
              </div>
            </fieldset>

            <div className="photo-field">
              <div className="photo-head">
                <span>사진 (선택, 최대 {REPORT_PHOTO_LIMIT}장)</span>
                <label className="photo-add">
                  사진 고르기
                  <input
                    type="file"
                    accept={ACCEPTED}
                    multiple
                    onChange={pickPhotos}
                    disabled={photos.length >= REPORT_PHOTO_LIMIT}
                  />
                </label>
              </div>
              {previews.length > 0 && (
                <ul className="photo-list">
                  {previews.map((url, index) => (
                    <li key={url}>
                      <img src={url} alt={`첨부한 사진 ${index + 1}`} />
                      <button
                        type="button"
                        onClick={() =>
                          setPhotos((prev) =>
                            prev.filter((_, i) => i !== index),
                          )
                        }
                        aria-label={`사진 ${index + 1} 빼기`}
                      >
                        ×
                      </button>
                    </li>
                  ))}
                </ul>
              )}
              <p className="hint">
                얼굴이나 차 번호는 안 나오게 찍어 주세요. 시설이 잘 보이면
                좋아요.
              </p>
            </div>

            <label className="field">
              더 하실 말씀 (선택)
              <textarea
                value={note}
                onChange={(event) => setNote(event.target.value)}
                placeholder="예: 정문 왼쪽에 경사로가 있고, 화장실은 1층에만 있어요."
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
              {sending ? "보내는 중이에요" : "제보 보내기"}
              <span aria-hidden="true">→</span>
            </button>
            <p className="hint center">
              로그인 안 해도 돼요. 확인 전까지는 다른 사람에게 안 보여요.
            </p>
          </form>
        )}
      </div>
    </div>
  );
}
