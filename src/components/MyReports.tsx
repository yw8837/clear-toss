import { useEffect, useState } from "react";
import { loadFieldCheckStatus } from "../lib/api";
import { loadMyReports } from "../lib/storage";
import type { FieldCheckStatus } from "../types";

function statusText(found: FieldCheckStatus | null | undefined): string {
  if (found === undefined) return "확인하고 있어요";
  if (found === null) return "지금은 상태를 불러오지 못했어요";
  if (found.status === "pending") return "검수를 기다리고 있어요";
  if (found.status === "rejected") {
    return `공개하지 않았어요${found.reviewerNote ? `. ${found.reviewerNote}` : ""}`;
  }
  if (!found.rewardWon) return "공개했어요. 고맙습니다";
  return found.rewardPaid
    ? `공개했어요. 리워드 ${found.rewardWon.toLocaleString()}원을 드렸어요`
    : `공개했어요. 리워드 ${found.rewardWon.toLocaleString()}원을 준비하고 있어요`;
}

/** 이 기기에서 보낸 측정 제보와 검수·리워드 상태. */
export default function MyReports() {
  const [reports] = useState(loadMyReports);
  const [found, setFound] = useState<Record<string, FieldCheckStatus | null>>(
    {},
  );
  useEffect(() => {
    let open = true;
    reports.forEach(({ receiptNo }) => {
      void loadFieldCheckStatus(receiptNo).then((status) => {
        if (open) setFound((prev) => ({ ...prev, [receiptNo]: status }));
      });
    });
    return () => {
      open = false;
    };
  }, [reports]);

  if (!reports.length) return null;
  return (
    <section className="my-reports" aria-labelledby="my-reports-heading">
      <h2 id="my-reports-heading">내가 보낸 제보</h2>
      <ul>
        {reports.map(({ receiptNo, placeName }) => (
          <li key={receiptNo}>
            <b>{placeName}</b>
            <p>{statusText(found[receiptNo])}</p>
            <small>{receiptNo}</small>
          </li>
        ))}
      </ul>
    </section>
  );
}
