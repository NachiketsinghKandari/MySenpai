import { BookOpenCheck, Home, LogOut, Sparkles } from 'lucide-react';
import { Link, useLocation } from '../lib/router';
import { useAuth } from '../lib/auth';

export function AppHeader() {
  const { user, signOut } = useAuth();
  const { pathname } = useLocation();
  const isTeacher = pathname.startsWith('/teacher');

  return (
    <header className="site-header">
      <div className="header-inner">
        <Link to="/" className="brand" aria-label="MySenpai home">
          <span className="brand-mark" aria-hidden="true">
            <span>🌿</span>
            <span className="brand-spark">✦</span>
          </span>
          <span className="brand-copy">
            <span className="brand-name">MySenpai</span>
            <span className="brand-sub">Learn by saying it out loud</span>
          </span>
        </Link>

        <nav className="main-nav" aria-label="Main navigation">
          <Link to="/" className={`nav-link ${!isTeacher ? 'is-active' : ''}`}>
            <Home size={17} aria-hidden="true" />
            <span>Learn</span>
          </Link>
        </nav>

        <div className="header-account">
          <span className="xp-chip" title="Experience points">
            <Sparkles size={15} aria-hidden="true" />
            {user?.xp ?? 0} XP
          </span>
          <span className="profile-button profile-button-static">
            <span className={`avatar avatar-small avatar-${user?.avatar_tone ?? 'teal'}`}>
              {user?.name.slice(0, 1) ?? 'M'}
            </span>
            <span className="profile-button-copy">
              <strong>{user?.name ?? 'MySenpai'}</strong>
              <small>{user?.role === 'teacher' ? 'Teacher' : 'Class 7'}</small>
            </span>
          </span>
          <button type="button" className="icon-button header-signout" onClick={signOut} aria-label="Sign out">
            <LogOut size={17} />
          </button>
        </div>
      </div>
    </header>
  );
}

export function AppFooter() {
  return (
    <footer className="site-footer">
      <div className="footer-inner">
        <div className="footer-brand">
          <BookOpenCheck size={18} aria-hidden="true" />
          <span>MySenpai is a voice-first learning prototype.</span>
        </div>
        <p>
          Sessions are saved to your account so you can continue on another device. Teacher review
          and classroom tools are next.
        </p>
      </div>
    </footer>
  );
}
