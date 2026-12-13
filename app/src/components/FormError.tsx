import type { ReactNode } from 'react';

/** The one form-error paragraph. Renders nothing when there is no message. */
export function FormError({ children, live = false }: { children: ReactNode; live?: boolean }) {
  if (!children) return null;
  return (
    <p className="form-error" role="alert" aria-live={live ? 'polite' : undefined}>
      {children}
    </p>
  );
}
