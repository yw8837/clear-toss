/** 웹 버전에서 `@toss/tds-mobile`을 대신하는 확인 창.
 *
 * vite.web.config.ts의 alias로 바뀌므로 화면 코드는 두 버전이 같다.
 * 브라우저의 <dialog>를 써서 초점 이동과 Esc 닫기를 따로 만들지 않는다.
 */
import { createContext, useContext, useEffect, useRef, useState } from "react";

interface ConfirmOptions {
  title: string;
  description?: string;
  confirmButton: string;
  cancelButton: string;
}
type OpenConfirm = (options: ConfirmOptions) => Promise<boolean>;

const DialogContext = createContext<OpenConfirm | null>(null);

export function DialogProvider({ children }: { children: React.ReactNode }) {
  const ref = useRef<HTMLDialogElement>(null);
  const [pending, setPending] = useState<
    (ConfirmOptions & { resolve: (ok: boolean) => void }) | null
  >(null);
  const [openConfirm] = useState<OpenConfirm>(
    () => (options: ConfirmOptions) =>
      new Promise<boolean>((resolve) => setPending({ ...options, resolve })),
  );

  useEffect(() => {
    if (pending) ref.current?.showModal();
  }, [pending]);

  function close(ok: boolean) {
    ref.current?.close();
    pending?.resolve(ok);
    setPending(null);
  }

  return (
    <DialogContext.Provider value={openConfirm}>
      {children}
      <dialog
        ref={ref}
        className="web-dialog"
        aria-labelledby="web-dialog-title"
        onCancel={(event) => {
          event.preventDefault();
          close(false);
        }}
      >
        {pending && (
          <>
            <h2 id="web-dialog-title">{pending.title}</h2>
            {pending.description && <p>{pending.description}</p>}
            <div>
              <button type="button" onClick={() => close(false)}>
                {pending.cancelButton}
              </button>
              <button
                type="button"
                className="confirm"
                onClick={() => close(true)}
              >
                {pending.confirmButton}
              </button>
            </div>
          </>
        )}
      </dialog>
    </DialogContext.Provider>
  );
}

// eslint-disable-next-line react-refresh/only-export-components
export function useDialog(): { openConfirm: OpenConfirm } {
  const openConfirm = useContext(DialogContext);
  if (!openConfirm) throw new Error("DialogProvider 안에서만 쓸 수 있어요.");
  return { openConfirm };
}
