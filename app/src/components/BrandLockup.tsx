import { BrandMark } from './BrandMark';

/**
 * The auth-page brand lockup: the flame inside a rounded app-icon tile with
 * the MySenpai wordmark beside it (owner request, 13 Dec 2026). Left-aligned
 * by design — never centred — on both the mobile column and the desktop story
 * panel. The app bar keeps its own D21 lockup.
 */
export function BrandLockup({ className = '' }: { className?: string }) {
  return (
    <div className={`brand-lockup ${className}`.trim()} role="img" aria-label="MySenpai">
      <span className="brand-lockup-tile" aria-hidden="true">
        <BrandMark size={44} />
      </span>
      <span className="brand-lockup-name" aria-hidden="true">
        MySenpai
      </span>
    </div>
  );
}
