// 들어온 길 구분. 실행: node --test scripts/entry.test.mjs
import assert from "node:assert/strict";
import { registerHooks } from "node:module";
import test from "node:test";

// 화면 코드는 확장자 없이 불러오므로 시험할 때만 .ts를 붙여 준다.
registerHooks({
  resolve: (name, context, next) =>
    next(/^\.\.?\/[^.]+$/.test(name) ? `${name}.ts` : name, context),
});
const { readMeasureLink, readSharedTrip, readVisitSource, sharedTripPath } = await import(
  "../src/lib/entry.ts"
);

test("장소 페이지, 지역 페이지, 공유 링크, 바로 방문을 나눈다", () => {
  assert.equal(readVisitSource(""), "direct");
  assert.equal(readVisitSource("?region=부산&needs=휠체어&from=place"), "place");
  assert.equal(readVisitSource("?region=부산&needs=휠체어&from=region"), "region");
  assert.equal(readVisitSource(sharedTripPath("부산", "휠체어").slice(1)), "share");
  assert.equal(readVisitSource("?from=<script>"), "direct");
});

test("장소 페이지의 링크로 열면 그 장소를 바로 찾는다", () => {
  assert.deepEqual(readSharedTrip("?region=태종대&needs=휠체어&from=place"), {
    region: "태종대",
    needs: "휠체어",
  });
});

test("시설 관리와 제보 목록에서 온 링크만 측정 화면을 연다", () => {
  const link = `?${new URLSearchParams({ measure: "7", name: "시험관", address: "부산 영도구" })}`;
  assert.deepEqual(readMeasureLink(link), {
    place: { 콘텐츠ID: "7", 이름: "시험관", 주소: "부산 영도구" },
    byFacility: false,
  });
  assert.equal(readMeasureLink(`${link}&by=facility`).byFacility, true);
  for (const bad of ["", "?measure=7", "?measure=a&name=x", `?measure=7&name=${"가".repeat(81)}`])
    assert.equal(readMeasureLink(bad), null);
});
