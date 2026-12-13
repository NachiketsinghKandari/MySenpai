import { Sprout } from 'lucide-react';

/** The one auth-page brand lockup: mark, product name, and the promise. */
export function AuthBrand({ size = 22 }: { size?: number }) {
  return (
    <div className="auth-brand">
      <span className="brand-mark" aria-hidden="true">
        <Sprout size={size} />
      </span>
      <span>
        <strong>MySenpai</strong>
        <small>Learn by saying it out loud</small>
      </span>
    </div>
  );
}
