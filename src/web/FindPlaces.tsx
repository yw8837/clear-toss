import { useEffect, useMemo, useState } from "react";
import { loadPlaces } from "../lib/api";
import {
  checkFit,
  FIT_RANGE,
  hasFitProfile,
  type FitProfile,
  type FitState,
} from "../lib/fit";
import { loadFitProfile, saveFitProfile } from "../lib/storage";
import type { Place } from "../types";

const CITIES = [
  "Seoul",
  "Busan",
  "Jeju",
  "Gangwon",
  "Gyeonggi",
  "Incheon",
  "Gyeongbuk",
  "Gyeongnam",
  "Jeonbuk",
  "Jeonnam",
  "Chungbuk",
  "Chungnam",
  "Daegu",
  "Daejeon",
  "Gwangju",
  "Ulsan",
  "Sejong",
];
const CATEGORIES = [
  ["관광지", "Attractions"],
  ["숙박", "Places to stay"],
  ["문화시설", "Museums and culture"],
  ["음식점", "Restaurants"],
  ["쇼핑", "Shopping"],
  ["레포츠", "Outdoor activities"],
] as const;
const SIZES = [
  ["widthCm", "Widest part of your wheelchair"],
  ["maxStepCm", "Highest step you can manage without help"],
  ["seatHeightCm", "Seat height, to compare with beds"],
] as const;
const VERDICT: Record<FitState, { symbol: string; text: string }> = {
  fit: { symbol: "✓", text: "Fits what you entered" },
  tight: { symbol: "!", text: "Possible, but tight or worth checking" },
  unfit: { symbol: "×", text: "Something does not fit" },
  unknown: { symbol: "?", text: "Not enough is known yet" },
};
const ORDER: FitState[] = ["fit", "tight", "unknown", "unfit"];
const PAGE = 20;

type Unit = "cm" | "in";
type SizeKey = (typeof SIZES)[number][0];

const show = (cm: number | null, unit: Unit) =>
  cm === null ? "" : String(unit === "cm" ? cm : +(cm / 2.54).toFixed(1));

function SizeField({
  id,
  label,
  unit,
  value,
  onChange,
}: {
  id: SizeKey;
  label: string;
  unit: Unit;
  value: number | null;
  onChange: (value: number | null) => void;
}) {
  const [text, setText] = useState(() => show(value, unit));
  const [min, max] = FIT_RANGE[id].map((size) =>
    unit === "cm" ? size : +(size / 2.54).toFixed(1),
  );
  const [error, setError] = useState("");

  function change(next: string) {
    setText(next);
    const number = Number(next);
    if (!next.trim()) {
      setError("");
      onChange(null);
    } else if (!Number.isFinite(number) || number < min || number > max) {
      // 읽을 수 없는 값으로 비교하면 엉뚱한 판정이 나오므로 비워 둔다.
      setError(`Enter a number from ${min} to ${max} ${unit}.`);
      onChange(null);
    } else {
      setError("");
      onChange(
        unit === "cm"
          ? number
          : Math.min(
              FIT_RANGE[id][1],
              Math.max(FIT_RANGE[id][0], +(number * 2.54).toFixed(1)),
            ),
      );
    }
  }

  return (
    <div className="size">
      <label htmlFor={id}>{label}</label>
      <span>
        <input
          id={id}
          inputMode="decimal"
          value={text}
          aria-invalid={!!error}
          aria-describedby={error ? `${id}-error` : undefined}
          onChange={(event) => change(event.target.value)}
        />
        {unit}
      </span>
      {error && (
        <p className="error" id={`${id}-error`}>
          {error}
        </p>
      )}
    </div>
  );
}

function PlaceCard({
  place,
  profile,
  isStay,
}: {
  place: Place;
  profile: FitProfile;
  isStay: boolean;
}) {
  const result = checkFit(place, profile, isStay, "en");
  const verdict = VERDICT[result.state];
  const known = result.items.filter((item) => !item.noInfo);
  const unknown = result.items.filter((item) => item.noInfo);
  const measured = Object.keys(place.실측 ?? {}).length;
  return (
    <li className="place">
      <h3 lang="ko">{place.이름}</h3>
      <p className="address" lang="ko">
        {place.주소}
      </p>
      {result.items.length > 0 && (
        <>
          <p className={`verdict ${result.state}`}>
            <b aria-hidden="true">{verdict.symbol}</b> {verdict.text}
          </p>
          <ul className="reasons">
            {known.map((item) => (
              <li key={item.label}>
                <b>{item.label}.</b> {item.reason}
                {item.original && (
                  <>
                    : <span lang="ko">{item.original}</span>
                  </>
                )}
              </li>
            ))}
            {unknown.length > 0 && (
              <li>
                <b>Not known.</b> {unknown.map((item) => item.label).join(", ")}
              </li>
            )}
          </ul>
        </>
      )}
      <p className="source">
        {measured
          ? `${measured} details measured on site`
          : "Public listing only. Nobody has measured this place yet"}
      </p>
      <a href={`/en/place/${place.콘텐츠ID}`}>
        See details<span className="hidden"> of {place.이름}</span>
      </a>
    </li>
  );
}

export default function FindPlaces() {
  const [city, setCity] = useState(() => {
    const wanted = new URLSearchParams(window.location.search).get("city");
    return (
      CITIES.find((name) => name.toLowerCase() === wanted) ?? "Seoul"
    ).toLowerCase();
  });
  const [category, setCategory] = useState<string>("관광지");
  const [unit, setUnit] = useState<Unit>("cm");
  const [profile, setProfile] = useState(loadFitProfile);
  const [shown, setShown] = useState(PAGE);
  const [attempt, setAttempt] = useState(0);
  const key = `${city}/${category}/${attempt}`;
  const [loaded, setLoaded] = useState<{
    key: string;
    data: { total: number; places: Place[] } | null;
  } | null>(null);
  const waiting = loaded?.key !== key;
  const data = waiting ? null : loaded.data;
  const isStay = category === "숙박";

  useEffect(() => {
    let open = true;
    void loadPlaces(city, category).then((found) => {
      if (open) setLoaded({ key, data: found });
    });
    return () => {
      open = false;
    };
  }, [city, category, key]);

  const places = useMemo(() => {
    const list = data?.places ?? [];
    if (!hasFitProfile(profile)) return list;
    const rank = (place: Place) =>
      ORDER.indexOf(checkFit(place, profile, isStay, "en").state);
    return list
      .map((place) => ({ place, rank: rank(place) }))
      .sort((a, b) => a.rank - b.rank)
      .map(({ place }) => place);
  }, [data, profile, isStay]);

  function change(next: Partial<FitProfile>) {
    const merged = { ...profile, ...next };
    setProfile(merged);
    saveFitProfile(merged);
    setShown(PAGE);
  }

  return (
    <>
      <header>
        <a href="/en/region">StepFree Trip</a>
        <a href="/" lang="ko">
          한국어
        </a>
      </header>
      <main>
        <h1>Will it fit your wheelchair?</h1>
        <p>
          Enter your sizes once. We compare them with places in Korea and tell
          you what fits, what does not, and what nobody has checked yet.
        </p>

        <section aria-labelledby="you">
          <h2 id="you">About you</h2>
          <fieldset className="units">
            <legend>Units</legend>
            {(["cm", "in"] as const).map((name) => (
              <label key={name}>
                <input
                  type="radio"
                  name="unit"
                  checked={unit === name}
                  onChange={() => setUnit(name)}
                />
                {name === "cm" ? "Centimeters" : "Inches"}
              </label>
            ))}
          </fieldset>
          {SIZES.map(([id, label]) => (
            <SizeField
              key={`${id}-${unit}`}
              id={id}
              label={label}
              unit={unit}
              value={profile[id]}
              onChange={(value) => change({ [id]: value })}
            />
          ))}
          {(
            [
              ["needToilet", "I need an accessible restroom"],
              ["needElevator", "I need an elevator"],
            ] as const
          ).map(([id, label]) => (
            <label className="check" key={id}>
              <input
                type="checkbox"
                checked={profile[id]}
                onChange={(event) => change({ [id]: event.target.checked })}
              />
              {label}
            </label>
          ))}
          <p className="note">
            Your sizes stay on this device. We never send them to our server.
          </p>
        </section>

        <section aria-labelledby="where">
          <h2 id="where">Where to?</h2>
          <div className="selects">
            <label>
              City or province
              <select
                value={city}
                onChange={(event) => {
                  setCity(event.target.value);
                  setShown(PAGE);
                }}
              >
                {CITIES.map((name) => (
                  <option key={name} value={name.toLowerCase()}>
                    {name}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Type of place
              <select
                value={category}
                onChange={(event) => {
                  setCategory(event.target.value);
                  setShown(PAGE);
                }}
              >
                {CATEGORIES.map(([value, label]) => (
                  <option key={value} value={value}>
                    {label}
                  </option>
                ))}
              </select>
            </label>
          </div>
        </section>

        <section aria-labelledby="places">
          <h2 id="places">Places</h2>
          <p role="status">
            {waiting
              ? "Loading places"
              : !data
                ? "We could not load places. Please try again."
                : !data.total
                  ? "No places are listed here yet."
                  : `${data.total.toLocaleString("en")} places${
                      data.total > data.places.length
                        ? `. We compared the ${data.places.length} with the most information`
                        : ""
                    }`}
          </p>
          {!waiting && !data && (
            <button type="button" onClick={() => setAttempt(attempt + 1)}>
              Try again
            </button>
          )}
          {!!data?.total && !hasFitProfile(profile) && (
            <p>Enter your sizes above to see which ones fit.</p>
          )}
          <ul className="places">
            {places.slice(0, shown).map((place) => (
              <PlaceCard
                key={place.콘텐츠ID}
                place={place}
                profile={profile}
                isStay={isStay}
              />
            ))}
          </ul>
          {places.length > shown && (
            <button type="button" onClick={() => setShown(shown + PAGE)}>
              Show more places
            </button>
          )}
        </section>
      </main>
      <footer>
        <p>
          Public data: Korea Tourism Organization, barrier-free travel
          information. Its text is shown in the original Korean. Conditions
          change, so please check with the venue before you go.
        </p>
      </footer>
    </>
  );
}
