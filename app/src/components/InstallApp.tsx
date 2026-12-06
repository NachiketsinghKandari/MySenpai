import { useEffect, useId, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { Download, Share2 } from 'lucide-react';
import { useInstallApp } from '../lib/pwa';
import { useToast } from './Toast';

interface InstallAppProps {
  variant: 'login' | 'account';
}

export function InstallApp({ variant }: InstallAppProps) {
  const { state, isInstallable, label, promptInstall, snooze } = useInstallApp();
  const [sheetOpen, setSheetOpen] = useState(false);
  const toast = useToast();

  if (!isInstallable && !sheetOpen) return null;

  async function activate() {
    if (state === 'ios-manual') {
      setSheetOpen(true);
      return;
    }

    const outcome = await promptInstall();
    if (outcome === 'failed' || outcome === 'unavailable') {
      toast('Could not open the install dialog. Try again.', 'error');
    }
  }

  const icon = state === 'ios-manual' ? <Share2 size={16} aria-hidden="true" /> : <Download size={16} aria-hidden="true" />;

  return (
    <>
      {variant === 'account' ? (
        <div className="account-install-wrap">
          <span className="account-install-rule" aria-hidden="true" />
          <button
            type="button"
            className="account-install"
            onClick={() => void activate()}
            aria-haspopup={state === 'ios-manual' ? 'dialog' : undefined}
          >
            {icon}
            {label}
          </button>
        </div>
      ) : (
        <button
          type="button"
          className="auth-install"
          onClick={() => void activate()}
          aria-haspopup={state === 'ios-manual' ? 'dialog' : undefined}
        >
          {icon}
          {label}
        </button>
      )}

      {sheetOpen && (
        <InstallSheet
          onClose={() => {
            setSheetOpen(false);
            snooze();
          }}
        />
      )}
    </>
  );
}

function InstallSheet({ onClose }: { onClose: () => void }) {
  const panelRef = useRef<HTMLDivElement>(null);
  const titleId = useId();
  // The caller passes an inline dismiss handler; keep it out of the effect
  // deps so the sheet does not re-run its focus trap on every parent render.
  const onCloseRef = useRef(onClose);
  useEffect(() => {
    onCloseRef.current = onClose;
  }, [onClose]);

  useEffect(() => {
    const previous = document.activeElement as HTMLElement | null;
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    panelRef.current?.focus();

    function onKeyDown(event: KeyboardEvent) {
      if (event.key === 'Escape') {
        event.preventDefault();
        onCloseRef.current();
        return;
      }
      if (event.key !== 'Tab') return;

      const focusable = panelRef.current?.querySelectorAll<HTMLElement>(
        'button, [href], input, select, textarea, [tabindex]:not([tabindex="-1"])',
      );
      if (!focusable || focusable.length === 0) {
        event.preventDefault();
        panelRef.current?.focus();
        return;
      }
      const first = focusable[0];
      const last = focusable[focusable.length - 1];
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
    }

    document.addEventListener('keydown', onKeyDown);
    return () => {
      document.removeEventListener('keydown', onKeyDown);
      document.body.style.overflow = previousOverflow;
      previous?.focus();
    };
  }, []);

  return createPortal(
    <div
      className="install-sheet-backdrop"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
    >
      <div
        ref={panelRef}
        className="install-sheet"
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        tabIndex={-1}
      >
        <div className="install-sheet-head">
          <div>
            <h2 id={titleId}>Add MySenpai to your Home Screen</h2>
            <p>It opens without the browser bar.</p>
          </div>
        </div>

        <ol className="install-steps">
          <li>Tap the Share button.</li>
          <li>Choose Add to Home Screen.</li>
          <li>Tap Add.</li>
        </ol>

        <p className="install-note">You&apos;ll sign in again in the installed app.</p>

        <button type="button" className="install-sheet-done" onClick={onClose}>
          Close
        </button>
      </div>
    </div>,
    document.body,
  );
}
