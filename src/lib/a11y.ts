import type { KeyboardEvent } from "react";

const STEP: Record<string, number> = {
  ArrowRight: 1,
  ArrowDown: 1,
  ArrowLeft: -1,
  ArrowUp: -1,
};

/** 하나만 고르는 단추 묶음에서 화살표로 다음 것을 고른다. 화면 낭독기가 라디오 단추에 기대하는 동작이다. */
export function moveRadio(event: KeyboardEvent<HTMLElement>) {
  const step = STEP[event.key];
  if (!step) return;
  const radios = [
    ...event.currentTarget.querySelectorAll<HTMLElement>("[role=radio]"),
  ];
  const now = radios.indexOf(document.activeElement as HTMLElement);
  if (now < 0) return;
  event.preventDefault();
  const next = radios[(now + step + radios.length) % radios.length];
  next.focus();
  next.click();
}

/** 열린 창 안에서만 Tab이 돌게 한다. */
export function keepTabInside(event: globalThis.KeyboardEvent, box: HTMLElement) {
  if (event.key !== "Tab") return;
  const items = [
    ...box.querySelectorAll<HTMLElement>(
      "a[href], button, input, select, textarea, summary",
    ),
  ].filter((item) => !item.matches(":disabled") && item.offsetParent !== null);
  if (!items.length) return;
  const first = items[0];
  const last = items[items.length - 1];
  const now = document.activeElement;
  if (event.shiftKey && (now === first || now === box)) {
    event.preventDefault();
    last.focus();
  } else if (!event.shiftKey && (now === last || !box.contains(now))) {
    event.preventDefault();
    first.focus();
  }
}
