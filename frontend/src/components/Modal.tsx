import { type ReactNode, useEffect, useRef } from "react";

/** A native <dialog>: focus stays inside, Escape closes it, and focus returns afterwards. */
export default function Modal({
  label,
  wide = false,
  onClose,
  children,
}: {
  label: string;
  wide?: boolean;
  onClose: () => void;
  children: ReactNode;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const dialog = ref.current;
    dialog?.showModal();
    return () => dialog?.close();
  }, []);
  return (
    <dialog
      ref={ref}
      className={`dialog${wide ? " dialog--wide" : ""}`}
      aria-label={label}
      onCancel={(event) => {
        event.preventDefault();
        onClose();
      }}
    >
      <button type="button" className="dialog__close" aria-label="Close" onClick={onClose}>
        ×
      </button>
      {children}
    </dialog>
  );
}
