import { useEffect, useRef, useState } from 'react';
import {
  ChevronDown,
  Flame,
  GraduationCap,
  Home,
  LogOut,
  Star,
  Sprout,
  UserPlus,
} from 'lucide-react';
import { Link, useLocation } from '../lib/router';
import { useAuth } from '../lib/auth';
import { PRIMARY_LANGUAGE_OPTIONS } from '../lib/languages';
import { plural } from '../lib/plural';
import type { PrimaryLanguage } from '../lib/api';
import { InstallApp } from './InstallApp';

export function AppHeader() {
  const { user, signOut, updatePrimaryLanguage } = useAuth();
  const { pathname } = useLocation();
  const isTeacher = pathname.startsWith('/teacher');
  const [accountOpen, setAccountOpen] = useState(false);
  const [languageBusy, setLanguageBusy] = useState(false);
  const accountRef = useRef<HTMLDivElement>(null);

  async function changeLanguage(language: PrimaryLanguage) {
    setLanguageBusy(true);
    try {
      await updatePrimaryLanguage(language);
    } finally {
      setLanguageBusy(false);
    }
  }

  useEffect(() => {
    setAccountOpen(false);
  }, [pathname]);

  useEffect(() => {
    if (!accountOpen) return;
    function handlePointer(event: MouseEvent) {
      if (accountRef.current && !accountRef.current.contains(event.target as Node)) {
        setAccountOpen(false);
      }
    }
    function handleKey(event: KeyboardEvent) {
      if (event.key === 'Escape') setAccountOpen(false);
    }
    document.addEventListener('pointerdown', handlePointer);
    document.addEventListener('keydown', handleKey);
    return () => {
      document.removeEventListener('pointerdown', handlePointer);
      document.removeEventListener('keydown', handleKey);
    };
  }, [accountOpen]);

  return (
    <header className="site-header">
      <div className="header-inner">
        <Link to="/" className="brand" aria-label="MySenpai home">
          <span className="brand-mark" aria-hidden="true">
            <Sprout size={22} />
          </span>
          <span className="brand-copy">
            <span className="brand-name">MySenpai</span>
            <span className="brand-sub">Learn by saying it out loud</span>
          </span>
        </Link>

        <div className="header-right">
          <nav className="main-nav" aria-label="Main navigation">
            {user?.role === 'teacher' ? (
              <Link
                to="/teacher"
                className={`nav-link ${isTeacher ? 'is-active' : ''}`}
              >
                <GraduationCap size={17} aria-hidden="true" />
                <span>Studio</span>
              </Link>
            ) : (
              <Link
                to="/"
                className={`nav-link ${!isTeacher ? 'is-active' : ''}`}
              >
                <Home size={17} aria-hidden="true" />
                <span>Home</span>
              </Link>
            )}
          </nav>

          <div className="account-menu" ref={accountRef}>
            <button
              type="button"
              className="profile-button"
              aria-haspopup="dialog"
              aria-expanded={accountOpen}
              aria-label={`Account for ${user?.name ?? 'MySenpai'}`}
              onClick={() => setAccountOpen((open) => !open)}
            >
              <span className={`avatar avatar-small avatar-${user?.avatar_tone ?? 'teal'}`}>
                {user?.name.slice(0, 1) ?? 'M'}
              </span>
              <span className="profile-button-copy">
                <strong>{user?.name ?? 'MySenpai'}</strong>
                <small>{user?.role === 'teacher' ? 'Teacher' : (user?.class_level ?? 'Student')}</small>
              </span>
              <ChevronDown size={15} className="profile-chevron" aria-hidden="true" />
            </button>

            {accountOpen && (
              <div className="account-popover" role="dialog" aria-label="Account">
                <div className="account-popover-head">
                  <span className={`avatar avatar-medium avatar-${user?.avatar_tone ?? 'teal'}`}>
                    {user?.name.slice(0, 1) ?? 'M'}
                  </span>
                  <div className="account-popover-copy">
                    <strong>{user?.name ?? 'MySenpai'}</strong>
                    <small>{user?.email ?? ''}</small>
                  </div>
                </div>

                <div className="account-popover-meta">
                  {user?.role !== 'teacher' && (
                    <>
                      <span>
                        <Star size={14} aria-hidden="true" /> {user?.xp ?? 0} XP
                      </span>
                      {(user?.streak_weeks ?? 0) > 0 && (
                        <span>
                          <Flame size={14} aria-hidden="true" /> {user?.streak_weeks}{' '}
                          {plural(user?.streak_weeks ?? 0, 'week')} in a row
                        </span>
                      )}
                    </>
                  )}
                  {user?.class_level && (
                    <span className="account-class">{user.class_level}</span>
                  )}
                  <span className="account-role">
                    {user?.role === 'teacher' ? 'Teacher account' : 'Student account'}
                  </span>
                </div>

                {user?.role !== 'teacher' && (
                  <label className="account-language">
                    <span>App language</span>
                    <select
                      value={user?.primary_language ?? ''}
                      disabled={languageBusy}
                      onChange={(event) => {
                        if (event.target.value) {
                          void changeLanguage(event.target.value as PrimaryLanguage);
                        }
                      }}
                    >
                      {!user?.primary_language && (
                        <option value="" disabled>
                          Choose a language
                        </option>
                      )}
                      {PRIMARY_LANGUAGE_OPTIONS.map((option) => (
                        <option key={option.value} value={option.value}>
                          {option.nativeLabel}
                        </option>
                      ))}
                    </select>
                  </label>
                )}

                {user?.role !== 'teacher' && (
                  <Link
                    to="/join"
                    className="account-join"
                    onClick={() => setAccountOpen(false)}
                  >
                    <UserPlus size={16} aria-hidden="true" /> Join a class
                  </Link>
                )}

                <InstallApp variant="account" />

                <button type="button" className="account-signout" onClick={signOut}>
                  <LogOut size={16} aria-hidden="true" /> Sign out
                </button>
              </div>
            )}
          </div>
        </div>
      </div>
    </header>
  );
}
