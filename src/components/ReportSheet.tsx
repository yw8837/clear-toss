import { useState } from "react";
import {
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
import PhotoPicker from "./PhotoPicker";
import Sheet from "./Sheet";

interface Props {
  defaultNeed?: Need;
  onClose: () => void;
}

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
  const [sending, setSending] = useState(false);
  const [error, setError] = useState("");
  const [receipt, setReceipt] = useState<ReportReceipt | null>(null);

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
        setLocationError(
          "찾은 장소가 없어요. 지역명을 함께 넣어 다시 찾아보세요.",
        );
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

  async function send(event: React.FormEvent) {
    event.preventDefault();
    if (!placeName.trim()) return setError("장소 이름을 입력해 주세요.");
    if (!address.trim()) return setError("주소 또는 지역을 입력해 주세요.");
    if (!needs.length)
      return setError("어떤 조건에 도움이 되는지 골라 주세요.");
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
    <Sheet labelledBy="report-heading" closeLabel="제보 닫기" onClose={onClose}>
      {receipt ? (
        <div className="report-done">
          <p className="kicker">REPORT RECEIVED</p>
          <h2 id="report-heading">제보를 받았어요</h2>
          <p>
            보내주신 정보는 저희가 확인한 뒤 반영해요. 보통 3일에서 7일 걸려요.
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
            경사로나 엘리베이터를 직접 보셨다면 사진으로 보내주세요. 확인하고
            반영할게요.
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

          <section
            className="location-finder"
            aria-labelledby="location-search-title"
          >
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
            {locationError && (
              <p className="location-error" role="alert">
                {locationError}
              </p>
            )}
            {locationResults.length > 0 && (
              <ul className="location-results" aria-label="지도 검색 결과">
                {locationResults.map((location) => (
                  <li key={`${location.name}-${location.x}-${location.y}`}>
                    <button
                      type="button"
                      onClick={() => chooseLocation(location)}
                    >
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
    </Sheet>
  );
}
