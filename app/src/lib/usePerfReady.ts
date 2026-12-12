import { useEffect, useRef } from 'react';
import { recordScreenReady } from './perf';

/**
 * Record the first render where a screen has real data.
 *
 * Pages call this once with their loaded flag; the hook is monotonic, so a
 * background revalidation cannot record the same screen twice.
 */
export function usePerfReady(screen: string, ready: boolean): void {
  const recorded = useRef(false);
  useEffect(() => {
    if (!ready || recorded.current) return;
    recorded.current = true;
    recordScreenReady(screen);
  }, [ready, screen]);
}
