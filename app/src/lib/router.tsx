import { useSyncExternalStore } from 'react';
import type { AnchorHTMLAttributes } from 'react';
import { markRouteStart } from './perf';

let currentLocation = `${window.location.pathname}${window.location.search}`;
const listeners = new Set<() => void>();
// The first render has no click or popstate to open the stopwatch.
markRouteStart();

function publishLocation() {
  markRouteStart();
  currentLocation = `${window.location.pathname}${window.location.search}`;
  listeners.forEach((listener) => listener());
}

window.addEventListener('popstate', publishLocation);

export function navigate(to: string, options: { replace?: boolean } = {}): void {
  if (options.replace) {
    window.history.replaceState({}, '', to);
  } else {
    window.history.pushState({}, '', to);
  }
  publishLocation();
  const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  window.scrollTo({ top: 0, behavior: reduced ? 'auto' : 'smooth' });
}

export function useLocation(): { pathname: string; search: string; query: URLSearchParams } {
  const location = useSyncExternalStore(
    (listener) => {
      listeners.add(listener);
      return () => listeners.delete(listener);
    },
    () => currentLocation,
    () => currentLocation,
  );
  const [pathname, search = ''] = location.split('?');
  return { pathname, search: search ? `?${search}` : '', query: new URLSearchParams(search) };
}

interface LinkProps extends AnchorHTMLAttributes<HTMLAnchorElement> {
  to: string;
}

export function Link({ to, onClick, children, ...rest }: LinkProps) {
  return (
    <a
      href={to}
      onClick={(event) => {
        if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
        event.preventDefault();
        onClick?.(event);
        navigate(to);
      }}
      {...rest}
    >
      {children}
    </a>
  );
}
