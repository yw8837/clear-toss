import type { FacilityStatus, Place } from "../types";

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

export function checkFit(
  place: Place,
  profile: FitProfile,
  isStay = false,
): FitResult {
  const items: FitItem[] = [];

  const measured = (key: string) => place.실측?.[key];
  const number = (key: string) => {
    const value = measured(key)?.값;
    return typeof value === "number" ? value : null;
  };
  const publicFact = (key: string) =>
    place.시설상태?.find((fact) => fact.항목 === key);
  /** 1년이 지난 값으로는 맞는다고 말하지 않는다. */
  const fresh = (
    part: Omit<FitItem, "label">,
    ...keys: string[]
  ): Omit<FitItem, "label"> =>
    part.state !== "unfit" && keys.some((key) => measured(key)?.오래됨)
      ? { state: "unknown", reason: `${part.reason} · 1년이 지난 값이에요` }
      : part;

  if (profile.maxStepCm !== null) {
    items.push({ label: "입구 턱", ...stepPart(profile.maxStepCm) });
  }
  if (profile.widthCm !== null) {
    items.push({ label: "지나갈 폭", ...widthPart(profile.widthCm) });
  }
  if (profile.needToilet) {
    items.push({ label: "장애인 화장실", ...toiletPart() });
  }
  if (profile.needElevator) {
    items.push({ label: "엘리베이터", ...elevatorPart() });
  }
  if (isStay && profile.seatHeightCm !== null) {
    items.push({ label: "침대 높이", ...bedPart(profile.seatHeightCm) });
  }

  return { state: overall(items), items };

  function stepPart(max: number): Omit<FitItem, "label"> {
    const step = number("entrance_step");
    if (step !== null) {
      const bypass =
        measured("entrance_ramp")?.값 === true
          ? "경사로"
          : measured("alternative_entrance")?.값 === true
            ? "턱 없는 다른 입구"
            : "";
      if (step <= max) {
        return fresh(
          { state: "fit", reason: step === 0 ? "턱이 없어요" : `턱 ${step}cm` },
          "entrance_step",
        );
      }
      return bypass
        ? fresh(
            { state: "tight", reason: `턱 ${step}cm, ${bypass}가 있어요` },
            "entrance_step",
          )
        : {
            state: "unfit",
            reason: `턱 ${step}cm, 내 기준은 ${max}cm까지예요`,
          };
    }
    const exit = publicFact("exit");
    if (exit?.상태 === "unavailable") {
      return { state: "unfit", reason: `공공데이터: ${exit.내용}` };
    }
    if (
      exit?.상태 === "available" &&
      /(턱|단차|계단)\s*(이|가|은|는|도)?\s*없/.test(exit.내용)
    ) {
      return { state: "fit", reason: `공공데이터: ${exit.내용}` };
    }
    return exit
      ? {
          state: "unknown",
          reason: `턱 높이는 몰라요 · 공공데이터: ${exit.내용}`,
        }
      : {
          state: "unknown",
          reason: "턱 높이를 아직 재지 않았어요",
          noInfo: true,
        };
  }

  function gap(
    label: string,
    size: number,
    width: number,
  ): Omit<FitItem, "label"> {
    const reason = `${label} ${size}cm, 내 폭은 ${width}cm예요`;
    if (size < width) return { state: "unfit", reason };
    return size < width + WIDTH_MARGIN_CM
      ? { state: "tight", reason: `${reason}. 여유가 거의 없어요` }
      : { state: "fit", reason };
  }

  function widthPart(width: number): Omit<FitItem, "label"> {
    const spots = (
      [
        ["출입문", "entrance_door_width"],
        ["입구까지 길", "path_min_width"],
        ["실내 통로", "indoor_min_width"],
        ...(isStay ? ([["객실 문", "room_door_width"]] as const) : []),
      ] as const
    ).flatMap(([label, key]) => {
      const size = number(key);
      return size === null ? [] : [{ label, key, size }];
    });
    if (!spots.length) {
      return {
        state: "unknown",
        reason: "출입문 폭을 아직 재지 않았어요",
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
        reason: `${narrow.label}은 ${narrow.size}cm지만 출입문 폭을 몰라요`,
      };
    }
    return part;
  }

  function facility(key: string, publicKey: string): Omit<FitItem, "label"> {
    const value = measured(key);
    if (value) {
      return value.값 === true
        ? fresh({ state: "fit", reason: "현장에서 확인했어요" }, key)
        : { state: "unfit", reason: "현장에서 없다고 확인했어요" };
    }
    const fact = publicFact(publicKey);
    const states: Record<FacilityStatus, FitState> = {
      available: "fit",
      limited: "tight",
      unavailable: "unfit",
      unknown: "unknown",
    };
    return fact
      ? { state: states[fact.상태], reason: `공공데이터: ${fact.내용}` }
      : { state: "unknown", reason: "정보가 없어요", noInfo: true };
  }

  function toiletPart(): Omit<FitItem, "label"> {
    const parts = [facility("toilet_accessible", "restroom")];
    const door = number("toilet_door_width");
    if (door !== null && profile.widthCm !== null) {
      parts.push(
        fresh(gap("화장실 문", door, profile.widthCm), "toilet_door_width"),
      );
    }
    const step = number("toilet_step");
    if (
      step !== null &&
      profile.maxStepCm !== null &&
      step > profile.maxStepCm
    ) {
      parts.push({
        state: "unfit",
        reason: `화장실 턱 ${step}cm, 내 기준은 ${profile.maxStepCm}cm까지예요`,
      });
    }
    return worst(parts);
  }

  function elevatorPart(): Omit<FitItem, "label"> {
    const parts = [facility("elevator", "elevator")];
    const door = number("elevator_door_width");
    if (door !== null && profile.widthCm !== null) {
      parts.push(
        fresh(
          gap("엘리베이터 문", door, profile.widthCm),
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
        reason: "침대 높이를 아직 재지 않았어요",
        noInfo: true,
      };
    }
    const diff = Math.round(Math.abs(bed - seat) * 10) / 10;
    return fresh(
      {
        state: diff <= BED_GAP_CM ? "fit" : "tight",
        reason: `침대 ${bed}cm, 휠체어와 ${diff}cm 차이예요`,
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
