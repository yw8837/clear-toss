import { useEffect, useRef, type ReactNode } from "react";

interface Props {
  labelledBy: string;
  closeLabel: string;
  onClose: () => void;
  children: ReactNode;
}

/** 사용자가 직접 연 작성 화면. 배경 스크롤을 막고 닫기와 Esc를 지원한다. */
export default function Sheet({
  labelledBy,
  closeLabel,
  onClose,
  children,
}: Props) {
  const dialogRef = useRef<HTMLDivElement>(null);
  const closeRef = useRef(onClose);
  closeRef.current = onClose;

  useEffect(() => {
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    const frame = window.requestAnimationFrame(() => {
      dialogRef.current?.focus();
    });

    function onKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") {
        event.preventDefault();
        closeRef.current();
      }
    }
    document.addEventListener("keydown", onKeyDown);
    return () => {
      window.cancelAnimationFrame(frame);
      document.removeEventListener("keydown", onKeyDown);
      document.body.style.overflow = previousOverflow;
    };
  }, []);

  return (
    <div className="sheet-backdrop" role="presentation" onClick={onClose}>
      <div
        className="report-sheet"
        role="dialog"
        aria-modal="true"
        aria-labelledby={labelledBy}
        ref={dialogRef}
        tabIndex={-1}
        onClick={(event) => event.stopPropagation()}
      >
        <div className="sheet-handle" />
        <button
          type="button"
          className="sheet-close"
          onClick={onClose}
          aria-label={closeLabel}
        >
          닫기
        </button>
        {children}
      </div>
    </div>
  );
}
