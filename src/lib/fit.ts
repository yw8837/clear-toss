import type { FacilityFact, FacilityStatus, Place } from "../types";

/**
 * 내 조건과 장소를 항목별로 비교한다.
 *
 * 원칙
 * 1) 현장에서 잰 값이 있으면 그 값으로, 없으면 공공데이터 문장으로 본다.
 * 2) 둘 다 없으면 맞는지 모른다고 말한다. 모르는 것을 맞음으로 세지 않는다.
 * 3) 비교는 이 기기 안에서만 하고 내 조건을 서버로 보내지 않는다.
 */
export interface FitProfile {
  /** 휠체어나 유모차의 가장 넓은 폭 */
  widthCm: number | null;
  /** 도움 없이 넘을 수 있는 턱 */
  maxStepCm: number | null;
  /** 휠체어 앉는 면 높이. 숙소 침대와 비교한다. */
  seatHeightCm: number | null;
  needToilet: boolean;
  needElevator: boolean;
}

export const EMPTY_FIT: FitProfile = {
  widthCm: null,
  maxStepCm: null,
  seatHeightCm: null,
  needToilet: false,
  needElevator: false,
};

export const FIT_RANGE = {
  widthCm: [30, 120],
  maxStepCm: [0, 30],
  seatHeightCm: [30, 80],
} as const satisfies Record<string, readonly [number, number]>;

/** 문을 지날 때 손과 바퀴가 닿지 않도록 두는 여유. 서비스에서 정한 값이다. */
export const WIDTH_MARGIN_CM = 5;
/** 옮겨 앉기 편하다고 보는 침대와 휠체어의 높이 차이. 서비스에서 정한 값이다. */
export const BED_GAP_CM = 5;

export type FitState = "fit" | "tight" | "unfit" | "unknown";

export interface FitItem {
  label: string;
  state: FitState;
  reason: string;
  /** 알려진 내용이 전혀 없는 항목. 화면에서는 이름만 한 줄로 모은다. */
  noInfo?: true;
  /** 영어 화면에서 함께 보여줄 공공데이터의 한국어 원문. 번역하지 않는다. */
  original?: string;
}

export interface FitResult {
  state: FitState;
  items: FitItem[];
}

export function hasFitProfile(profile: FitProfile): boolean {
  return (
    profile.widthCm !== null ||
    profile.maxStepCm !== null ||
    profile.seatHeightCm !== null ||
    profile.needToilet ||
    profile.needElevator
  );
}

const SEVERITY: Record<FitState, number> = {
  fit: 0,
  tight: 1,
  unknown: 2,
  unfit: 3,
};

function worst(parts: Array<Omit<FitItem, "label">>): Omit<FitItem, "label"> {
  return parts.reduce((a, b) =>
    SEVERITY[b.state] > SEVERITY[a.state] ? b : a,
  );
}

export type FitLang = "ko" | "en";

/** 영어 이용자는 inch에 익숙한 경우가 많아 두 단위를 함께 쓴다. */
export const cmText = (value: number, lang: FitLang = "ko") =>
  lang === "ko"
    ? `${value}cm`
    : `${value} cm (${(value / 2.54).toFixed(1)} in)`;

const listing = (lang: FitLang, fact: FacilityFact, before = "") =>
  lang === "ko"
    ? { reason: `${before}공공데이터: ${fact.내용}` }
    : {
        reason: `${before}From the Korean public listing`,
        original: fact.내용,
      };

const KO = {
  step: "입구 턱",
  width: "지나갈 폭",
  toilet: "장애인 화장실",
  elevator: "엘리베이터",
  bed: "침대 높이",
  spots: {
    entrance_door_width: "출입문",
    path_min_width: "입구까지 길",
    indoor_min_width: "실내 통로",
    room_door_width: "객실 문",
  },
  toiletDoor: "화장실 문",
  elevatorDoor: "엘리베이터 문",
  ramp: "경사로",
  otherEntrance: "턱 없는 다른 입구",
  old: (reason: string) => `${reason} · 1년이 지난 값이에요`,
  conflict: (reason: string) =>
    `${reason} · 사람마다 값이 달라 다시 확인 중이에요`,
  noStep: "턱이 없어요",
  stepIs: (step: string) => `턱 ${step}`,
  bypass: (step: string, way: string) => `턱 ${step}, ${way}가 있어요`,
  stepOver: (step: string, max: string) =>
    `턱 ${step}, 내 기준은 ${max}까지예요`,
  stepUnclear: "턱 높이는 몰라요 · ",
  stepUnknown: "턱 높이를 아직 재지 않았어요",
  gap: (spot: string, size: string, mine: string) =>
    `${spot} ${size}, 내 폭은 ${mine}예요`,
  gapTight: (reason: string) => `${reason}. 여유가 거의 없어요`,
  widthUnknown: "출입문 폭을 아직 재지 않았어요",
  doorUnknown: (spot: string, size: string) =>
    `${spot}은 ${size}지만 출입문 폭을 몰라요`,
  roomDoorUnknown: (spot: string, size: string) =>
    `${spot}은 ${size}지만 객실 문 폭을 몰라요`,
  confirmed: "현장에서 확인했어요",
  absent: "현장에서 없다고 확인했어요",
  noInfo: "정보가 없어요",
  toiletStep: (step: string, max: string) =>
    `화장실 턱 ${step}, 내 기준은 ${max}까지예요`,
  bedUnknown: "침대 높이를 아직 재지 않았어요",
  bedIs: (bed: string, diff: string) =>
    `침대 ${bed}, 휠체어와 ${diff} 차이예요`,
};

const EN: typeof KO = {
  step: "Entrance step",
  width: "Width to pass",
  toilet: "Accessible restroom",
  elevator: "Elevator",
  bed: "Bed height",
  spots: {
    entrance_door_width: "Entrance door",
    path_min_width: "Path to the entrance",
    indoor_min_width: "Indoor passage",
    room_door_width: "Room door",
  },
  toiletDoor: "Restroom door",
  elevatorDoor: "Elevator door",
  ramp: "a ramp",
  otherEntrance: "another step-free entrance",
  old: (reason) => `${reason}. Measured more than a year ago`,
  conflict: (reason) =>
    `${reason}. Reports disagree, so it is being checked again`,
  noStep: "No step",
  stepIs: (step) => `Step of ${step}`,
  bypass: (step, way) => `Step of ${step}, but there is ${way}`,
  stepOver: (step, max) => `Step of ${step}. Your limit is ${max}`,
  stepUnclear: "Step height not known. ",
  stepUnknown: "Step height not measured yet",
  gap: (spot, size, mine) => `${spot} is ${size}. You need ${mine}`,
  gapTight: (reason) => `${reason}. Very little room to spare`,
  widthUnknown: "Entrance door width not measured yet",
  doorUnknown: (spot, size) =>
    `${spot} is ${size}, but the entrance door width is not known`,
  roomDoorUnknown: (spot, size) =>
    `${spot} is ${size}, but the room door width is not known`,
  confirmed: "Confirmed on site",
  absent: "Confirmed on site that there is none",
  noInfo: "No information",
  toiletStep: (step, max) => `Restroom step of ${step}. Your limit is ${max}`,
  bedUnknown: "Bed height not measured yet",
  bedIs: (bed, diff) => `Bed is ${bed}, ${diff} different from your seat`,
};

export function checkFit(
  place: Place,
  profile: FitProfile,
  isStay = false,
  lang: FitLang = "ko",
): FitResult {
  const t = lang === "ko" ? KO : EN;
  const cm = (value: number) => cmText(value, lang);
  const items: FitItem[] = [];

  const measured = (key: string) => place.실측?.[key];
  const number = (key: string) => {
    const value = measured(key)?.값;
    return typeof value === "number" ? value : null;
  };
  const publicFact = (key: string) =>
    place.시설상태?.find((fact) => fact.항목 === key);
  /** 1년이 지났거나 사람마다 다른 값으로는 맞는다고 말하지 않는다. */
  const fresh = (
    part: Omit<FitItem, "label">,
    ...keys: string[]
  ): Omit<FitItem, "label"> => {
    if (keys.some((key) => measured(key)?.확인정도 === "conflict")) {
      return { ...part, state: "unknown", reason: t.conflict(part.reason) };
    }
    return part.state !== "unfit" && keys.some((key) => measured(key)?.오래됨)
      ? { ...part, state: "unknown", reason: t.old(part.reason) }
      : part;
  };

  if (profile.maxStepCm !== null) {
    items.push({ label: t.step, ...stepPart(profile.maxStepCm) });
  }
  if (profile.widthCm !== null) {
    items.push({ label: t.width, ...widthPart(profile.widthCm) });
  }
  if (profile.needToilet) {
    items.push({ label: t.toilet, ...toiletPart() });
  }
  if (profile.needElevator) {
    items.push({ label: t.elevator, ...elevatorPart() });
  }
  if (isStay && profile.seatHeightCm !== null) {
    items.push({ label: t.bed, ...bedPart(profile.seatHeightCm) });
  }

  return { state: overall(items), items };

  function stepPart(max: number): Omit<FitItem, "label"> {
    const step = number("entrance_step");
    if (step !== null) {
      const bypass =
        measured("entrance_ramp")?.값 === true
          ? t.ramp
          : measured("alternative_entrance")?.값 === true
            ? t.otherEntrance
            : "";
      if (step <= max) {
        return fresh(
          { state: "fit", reason: step === 0 ? t.noStep : t.stepIs(cm(step)) },
          "entrance_step",
        );
      }
      return bypass
        ? fresh(
            { state: "tight", reason: t.bypass(cm(step), bypass) },
            "entrance_step",
          )
        : fresh(
            { state: "unfit", reason: t.stepOver(cm(step), cm(max)) },
            "entrance_step",
          );
    }
    const exit = publicFact("exit");
    if (exit?.상태 === "unavailable") {
      return { state: "unfit", ...listing(lang, exit) };
    }
    if (
      exit?.상태 === "available" &&
      /(턱|단차|계단)\s*(이|가|은|는|도)?\s*없/.test(exit.내용)
    ) {
      return { state: "fit", ...listing(lang, exit) };
    }
    return exit
      ? {
          state: "unknown",
          ...listing(lang, exit, t.stepUnclear),
        }
      : {
          state: "unknown",
          reason: t.stepUnknown,
          noInfo: true,
        };
  }

  function gap(
    label: string,
    size: number,
    width: number,
  ): Omit<FitItem, "label"> {
    const reason = t.gap(label, cm(size), cm(width));
    if (size < width) return { state: "unfit", reason };
    return size < width + WIDTH_MARGIN_CM
      ? { state: "tight", reason: t.gapTight(reason) }
      : { state: "fit", reason };
  }

  function widthPart(width: number): Omit<FitItem, "label"> {
    const keys = [
      "entrance_door_width",
      "path_min_width",
      "indoor_min_width",
      ...(isStay ? (["room_door_width"] as const) : []),
    ] as const;
    const spots = keys.flatMap((key) => {
      const size = number(key);
      return size === null ? [] : [{ label: t.spots[key], key, size }];
    });
    if (!spots.length) {
      return {
        state: "unknown",
        reason: t.widthUnknown,
        noInfo: true,
      };
    }
    const narrow = spots.reduce((a, b) => (b.size < a.size ? b : a));
    const part = fresh(gap(narrow.label, narrow.size, width), narrow.key);
    // 통로만 재고 문을 재지 않았다면 맞는다고 할 수 없다.
    if (
      (part.state === "fit" || part.state === "tight") &&
      number("entrance_door_width") === null
    ) {
      return {
        state: "unknown",
        reason: t.doorUnknown(narrow.label, cm(narrow.size)),
      };
    }
    if (
      isStay &&
      (part.state === "fit" || part.state === "tight") &&
      number("room_door_width") === null
    ) {
      return {
        state: "unknown",
        reason: t.roomDoorUnknown(narrow.label, cm(narrow.size)),
      };
    }
    return part;
  }

  function facility(key: string, publicKey: string): Omit<FitItem, "label"> {
    const value = measured(key);
    if (value) {
      return value.값 === true
        ? fresh({ state: "fit", reason: t.confirmed }, key)
        : fresh({ state: "unfit", reason: t.absent }, key);
    }
    const fact = publicFact(publicKey);
    const states: Record<FacilityStatus, FitState> = {
      available: "fit",
      limited: "tight",
      unavailable: "unfit",
      unknown: "unknown",
    };
    return fact
      ? { state: states[fact.상태], ...listing(lang, fact) }
      : { state: "unknown", reason: t.noInfo, noInfo: true };
  }

  function toiletPart(): Omit<FitItem, "label"> {
    const parts = [facility("toilet_accessible", "restroom")];
    const door = number("toilet_door_width");
    if (door !== null && profile.widthCm !== null) {
      parts.push(
        fresh(gap(t.toiletDoor, door, profile.widthCm), "toilet_door_width"),
      );
    }
    const step = number("toilet_step");
    if (
      step !== null &&
      profile.maxStepCm !== null &&
      step > profile.maxStepCm
    ) {
      parts.push(
        fresh(
          {
            state: "unfit",
            reason: t.toiletStep(cm(step), cm(profile.maxStepCm)),
          },
          "toilet_step",
        ),
      );
    }
    return worst(parts);
  }

  function elevatorPart(): Omit<FitItem, "label"> {
    const parts = [facility("elevator", "elevator")];
    const door = number("elevator_door_width");
    if (door !== null && profile.widthCm !== null) {
      parts.push(
        fresh(
          gap(t.elevatorDoor, door, profile.widthCm),
          "elevator_door_width",
        ),
      );
    }
    return worst(parts);
  }

  function bedPart(seat: number): Omit<FitItem, "label"> {
    const bed = number("bed_height");
    if (bed === null) {
      return {
        state: "unknown",
        reason: t.bedUnknown,
        noInfo: true,
      };
    }
    const diff = Math.round(Math.abs(bed - seat) * 10) / 10;
    return fresh(
      {
        state: diff <= BED_GAP_CM ? "fit" : "tight",
        reason: t.bedIs(cm(bed), cm(diff)),
      },
      "bed_height",
    );
  }
}

function overall(items: FitItem[]): FitState {
  if (!items.length) return "unknown";
  return worst(items).state;
}

/** 목록 순서용. 안 맞는 곳만 아래로 내리고, 모르는 곳은 지우지 않는다. */
export function fitRank(state: FitState): number {
  return state === "unfit" ? 2 : state === "unknown" ? 1 : 0;
}
