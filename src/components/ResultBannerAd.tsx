import { useEffect, useRef, useState } from "react";
import {
  attachResultBannerAd,
  type ResultBannerAdHandle,
} from "../lib/platform";

const adMode = (import.meta.env.VITE_TOSS_BANNER_AD_MODE ?? "off").trim();
const adGroupId =
  adMode === "off"
    ? ""
    : (import.meta.env.VITE_TOSS_BANNER_AD_GROUP_ID ?? "").trim();

export default function ResultBannerAd() {
  const targetRef = useRef<HTMLDivElement>(null);
  const [rendered, setRendered] = useState(false);

  useEffect(() => {
    const target = targetRef.current;
    if (!target || !adGroupId) return;

    let cancelled = false;
    let handle: ResultBannerAdHandle | null = null;
    setRendered(false);

    void attachResultBannerAd(target, adGroupId, {
      onRendered: () => {
        if (!cancelled) setRendered(true);
      },
      onFailed: () => {
        if (!cancelled) setRendered(false);
      },
    }).then((attached) => {
      if (cancelled) attached?.destroy();
      else handle = attached;
    });

    return () => {
      cancelled = true;
      handle?.destroy();
    };
  }, []);

  if (!adGroupId) return null;

  return (
    <div
      className={`result-banner-ad${rendered ? " is-rendered" : ""}`}
      aria-hidden={!rendered}
    >
      <div className="result-banner-ad__target" ref={targetRef} />
    </div>
  );
}
