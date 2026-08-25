import { useEffect, useRef, useState } from "react";
import { attachAppBannerAd, type AppBannerAdHandle } from "../lib/platform";

const adMode = (import.meta.env.VITE_TOSS_BANNER_AD_MODE ?? "off").trim();
const adGroupId =
  adMode === "off"
    ? ""
    : (import.meta.env.VITE_TOSS_BANNER_AD_GROUP_ID ?? "").trim();

type Props = {
  suspended?: boolean;
  onVisibilityChange?: (visible: boolean) => void;
};

export default function AppBannerAd({
  suspended = false,
  onVisibilityChange,
}: Props) {
  const targetRef = useRef<HTMLDivElement>(null);
  const [rendered, setRendered] = useState(false);

  useEffect(() => {
    setRendered(false);
    onVisibilityChange?.(false);
    const target = targetRef.current;
    if (!target || !adGroupId || suspended) return;

    let cancelled = false;
    let handle: AppBannerAdHandle | null = null;

    void attachAppBannerAd(target, adGroupId, {
      onRendered: () => {
        if (!cancelled) {
          setRendered(true);
          onVisibilityChange?.(true);
        }
      },
      onFailed: () => {
        if (!cancelled) {
          setRendered(false);
          onVisibilityChange?.(false);
        }
      },
    }).then((attached) => {
      if (cancelled) attached?.destroy();
      else handle = attached;
    });

    return () => {
      cancelled = true;
      handle?.destroy();
    };
  }, [onVisibilityChange, suspended]);

  if (!adGroupId) return null;

  const visible = rendered && !suspended;
  return (
    <aside
      className={`app-banner-ad${visible ? " is-rendered" : ""}`}
      aria-hidden={!visible}
      aria-label="광고"
    >
      <div className="app-banner-ad__target" ref={targetRef} />
    </aside>
  );
}
