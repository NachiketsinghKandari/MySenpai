import { useCallback, useEffect, useState } from 'react';
import { INSTALL_PROMPT_EVENT, INSTALL_SNOOZE_KEY } from './storageKeys';

export type InstallState = 'installed' | 'available' | 'ios-manual' | 'unsupported';
export type InstallOutcome = 'accepted' | 'dismissed' | 'failed' | 'unavailable';

interface BeforeInstallPromptEvent extends Event {
  prompt: () => Promise<void>;
  userChoice: Promise<{ outcome: 'accepted' | 'dismissed'; platform: string }>;
}

declare global {
  interface Window {
    __mysenpaiInstallPrompt?: BeforeInstallPromptEvent | null;
  }

  interface Navigator {
    standalone?: boolean;
  }
}

const SNOOZE_DAYS = 30;

function isIos(): boolean {
  if (typeof navigator === 'undefined') return false;
  const ua = navigator.userAgent;
  const iPadOs = /Macintosh/i.test(ua) && navigator.maxTouchPoints > 1;
  return /iPad|iPhone|iPod/i.test(ua) || iPadOs;
}

function isInAppBrowser(): boolean {
  if (typeof navigator === 'undefined') return false;
  const ua = navigator.userAgent;
  return /FBAN|FBAV|Instagram|WhatsApp|LinkedInApp|Twitter|Line\/|MicroMessenger|GSA\/|; wv\)/i.test(
    ua,
  );
}

export function isAppWindow(): boolean {
  if (typeof window === 'undefined') return false;
  if (navigator.standalone === true) return true;

  const standalone = window.matchMedia('(display-mode: standalone)').matches;
  const minimal = window.matchMedia('(display-mode: minimal-ui)').matches;
  // WebKit reports display-mode: fullscreen for a home-screen app on some iOS
  // versions, so only treat fullscreen as installed on iOS.
  const fullscreen = isIos() && window.matchMedia('(display-mode: fullscreen)').matches;
  return standalone || minimal || fullscreen;
}

function readSnoozed(): boolean {
  try {
    const raw = localStorage.getItem(INSTALL_SNOOZE_KEY);
    if (!raw) return false;
    const until = Date.parse(raw);
    return Number.isFinite(until) && until > Date.now();
  } catch {
    return false;
  }
}

function persistSnooze(): void {
  try {
    const until = new Date(Date.now() + SNOOZE_DAYS * 24 * 60 * 60 * 1000).toISOString();
    localStorage.setItem(INSTALL_SNOOZE_KEY, until);
  } catch {
    // Storage can be blocked. The row may return next time; that is fine.
  }
}

function readState(): { state: InstallState; snoozed: boolean } {
  if (typeof window === 'undefined') return { state: 'unsupported', snoozed: false };
  if (isAppWindow()) return { state: 'installed', snoozed: false };

  const snoozed = readSnoozed();
  if (snoozed) return { state: 'unsupported', snoozed: true };

  if (isInAppBrowser()) return { state: 'unsupported', snoozed: false };
  if (isIos()) return { state: 'ios-manual', snoozed: false };
  if (window.__mysenpaiInstallPrompt) return { state: 'available', snoozed: false };
  return { state: 'unsupported', snoozed: false };
}

function platformLabel(state: InstallState): string {
  return state === 'ios-manual' ? 'Add to Home Screen' : 'Install app';
}

export function useInstallApp() {
  const [install, setInstall] = useState(readState);

  useEffect(() => {
    function refresh() {
      setInstall(readState());
    }

    function onPrompt() {
      if (window.__mysenpaiInstallPrompt) {
        setInstall({ state: 'available', snoozed: false });
      }
    }

    function onInstalled() {
      setInstall({ state: 'installed', snoozed: false });
    }

    const standaloneQuery = window.matchMedia('(display-mode: standalone)');
    const minimalQuery = window.matchMedia('(display-mode: minimal-ui)');
    const fullscreenQuery = window.matchMedia('(display-mode: fullscreen)');

    window.addEventListener(INSTALL_PROMPT_EVENT, onPrompt);
    window.addEventListener('appinstalled', onInstalled);
    standaloneQuery.addEventListener('change', refresh);
    minimalQuery.addEventListener('change', refresh);
    fullscreenQuery.addEventListener('change', refresh);

    return () => {
      window.removeEventListener(INSTALL_PROMPT_EVENT, onPrompt);
      window.removeEventListener('appinstalled', onInstalled);
      standaloneQuery.removeEventListener('change', refresh);
      minimalQuery.removeEventListener('change', refresh);
      fullscreenQuery.removeEventListener('change', refresh);
    };
  }, []);

  const snooze = useCallback(() => {
    persistSnooze();
    setInstall({ state: 'unsupported', snoozed: true });
  }, []);

  const promptInstall = useCallback(async (): Promise<InstallOutcome> => {
    const event = window.__mysenpaiInstallPrompt;
    if (!event) return 'unavailable';

    window.__mysenpaiInstallPrompt = null;
    try {
      await event.prompt();
      const choice = await event.userChoice;
      if (choice.outcome === 'accepted') {
        setInstall({ state: 'installed', snoozed: false });
        return 'accepted';
      }
      persistSnooze();
      setInstall({ state: 'unsupported', snoozed: true });
      return 'dismissed';
    } catch {
      setInstall(readState());
      return 'failed';
    }
  }, []);

  const isInstallable = install.state === 'available' || install.state === 'ios-manual';

  return {
    state: install.state,
    snoozed: install.snoozed,
    isInstallable,
    label: platformLabel(install.state),
    promptInstall,
    snooze,
  };
}
