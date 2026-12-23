// 내 조건 비교 규칙. 실행: node --test scripts/fit.test.mjs
import assert from "node:assert/strict";
import test from "node:test";
import { checkFit, EMPTY_FIT, fitRank } from "../src/lib/fit.ts";

const ME = { ...EMPTY_FIT, widthCm: 65, maxStepCm: 2 };
const m = (값, 오래됨 = false) => ({
  값,
  오래됨,
  확인일: "2026-12-01",
  확인자: "surveyor",
});
const place = (실측, 시설상태 = []) => ({ 이름: "곳", 실측, 시설상태 });
const states = (result) =>
  Object.fromEntries(result.items.map((i) => [i.label, i.state]));

test("조건을 적지 않으면 비교하지 않는다", () => {
  assert.deepEqual(checkFit(place({}), EMPTY_FIT).items, []);
});

test("정보가 없으면 맞는다고 하지 않는다", () => {
  const result = checkFit(place(undefined), {
    ...ME,
    needToilet: true,
    needElevator: true,
  });
  assert.equal(result.state, "unknown");
  assert.ok(result.items.every((item) => item.state === "unknown"));
});

test("폭은 여유까지 본다", () => {
  const at = (cm) =>
    states(checkFit(place({ entrance_door_width: m(cm) }), ME))["지나갈 폭"];
  assert.deepEqual([64, 65, 69.9, 70].map(at), [
    "unfit",
    "tight",
    "tight",
    "fit",
  ]);
});

test("가장 좁은 곳이 기준이고, 문을 재지 않았으면 모름이다", () => {
  assert.equal(
    states(
      checkFit(
        place({ entrance_door_width: m(90), indoor_min_width: m(60) }),
        ME,
      ),
    )["지나갈 폭"],
    "unfit",
  );
  assert.equal(
    states(checkFit(place({ indoor_min_width: m(90) }), ME))["지나갈 폭"],
    "unknown",
  );
  assert.equal(
    states(checkFit(place({ indoor_min_width: m(50) }), ME))["지나갈 폭"],
    "unfit",
  );
});

test("턱이 높아도 경사로가 있으면 주의, 없으면 안 맞음", () => {
  assert.equal(
    states(checkFit(place({ entrance_step: m(2) }), ME))["입구 턱"],
    "fit",
  );
  assert.equal(
    states(checkFit(place({ entrance_step: m(10) }), ME))["입구 턱"],
    "unfit",
  );
  assert.equal(
    states(
      checkFit(place({ entrance_step: m(10), entrance_ramp: m(true) }), ME),
    )["입구 턱"],
    "tight",
  );
});

test("현장 값이 공공데이터보다 먼저다", () => {
  const fact = (상태, 내용) => [{ 항목: "exit", 이름: "주출입구", 상태, 내용 }];
  assert.equal(
    states(
      checkFit(
        place({ entrance_step: m(0) }, fact("unavailable", "턱이 있어 불가")),
        ME,
      ),
    )["입구 턱"],
    "fit",
  );
  assert.equal(
    states(checkFit(place({}, fact("unavailable", "턱이 있어 불가")), ME))[
      "입구 턱"
    ],
    "unfit",
  );
  assert.equal(
    states(checkFit(place({}, fact("available", "턱이 없어 접근 가능")), ME))[
      "입구 턱"
    ],
    "fit",
  );
  assert.equal(
    states(checkFit(place({}, fact("available", "휠체어 접근 가능")), ME))[
      "입구 턱"
    ],
    "unknown",
  );
});

test("1년이 지난 값으로는 맞는다고 하지 않지만, 안 맞음은 그대로 알린다", () => {
  assert.equal(
    states(checkFit(place({ entrance_step: m(0, true) }), ME))["입구 턱"],
    "unknown",
  );
  assert.equal(
    states(checkFit(place({ entrance_step: m(10, true) }), ME))["입구 턱"],
    "unfit",
  );
});

test("화장실은 있어도 문이 좁으면 안 맞음", () => {
  const me = { ...ME, needToilet: true };
  assert.equal(
    states(
      checkFit(
        place({ toilet_accessible: m(true), toilet_door_width: m(60) }),
        me,
      ),
    )["장애인 화장실"],
    "unfit",
  );
  assert.equal(
    states(checkFit(place({ toilet_accessible: m(false) }), me))[
      "장애인 화장실"
    ],
    "unfit",
  );
});

test("침대 높이는 숙소에서만 비교한다", () => {
  const me = { ...EMPTY_FIT, seatHeightCm: 50 };
  assert.equal(checkFit(place({ bed_height: m(55) }), me).items.length, 0);
  assert.equal(checkFit(place({ bed_height: m(55) }), me, true).state, "fit");
  assert.equal(checkFit(place({ bed_height: m(62) }), me, true).state, "tight");
});

test("안 맞는 곳만 뒤로 보내고 모르는 곳은 그 앞에 둔다", () => {
  assert.deepEqual(
    ["unfit", "unknown", "tight", "fit"].map(fitRank),
    [2, 1, 0, 0],
  );
});

test("영어로도 같은 판정을 하고 두 단위를 함께 쓴다", () => {
  const me = { ...EMPTY_FIT, widthCm: 65, maxStepCm: 2, needToilet: true };
  const spot = {
    ...place({ entrance_door_width: m(80), entrance_step: m(12) }),
    시설상태: [
      {
        항목: "restroom",
        이름: "화장실",
        내용: "화장실 있음",
        상태: "available",
      },
    ],
  };
  const korean = checkFit(spot, me);
  const english = checkFit(spot, me, false, "en");
  assert.deepEqual(
    english.items.map((item) => item.state),
    korean.items.map((item) => item.state),
  );
  assert.match(english.items[0].reason, /12 cm \(4\.7 in\)/);
  const mixed = english.items.map((item) => `${item.label} ${item.reason}`);
  assert.doesNotMatch(mixed.join(" "), /[가-힣]/);
  assert.equal(english.items[2].original, "화장실 있음");
});

test("사람마다 값이 다르면 맞음도 안 맞음도 아니다", () => {
  const me = { ...EMPTY_FIT, maxStepCm: 2 };
  for (const step of [0, 9]) {
    const spot = place({
      entrance_step: { ...m(step), 확인정도: "conflict" },
    });
    assert.equal(checkFit(spot, me).state, "unknown");
  }
});

test("숙소는 객실 문까지 재야 폭이 맞는다고 한다", () => {
  const width = (실측) => states(checkFit(place(실측), ME, true))["지나갈 폭"];
  assert.equal(width({ entrance_door_width: m(90) }), "unknown");
  assert.equal(
    width({ entrance_door_width: m(90), room_door_width: m(80) }),
    "fit",
  );
  assert.equal(width({ entrance_door_width: m(60) }), "unfit");
  // 숙소가 아니면 객실 문을 묻지 않는다.
  assert.equal(
    states(checkFit(place({ entrance_door_width: m(90) }), ME))["지나갈 폭"],
    "fit",
  );
});
