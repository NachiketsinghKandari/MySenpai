import { BookOpenCheck, GraduationCap, Home, Sparkles, UserRound } from 'lucide-react';
import { Link, useLocation } from '../lib/router';
import { getCurrentClassroom, getCurrentStudent, useStore } from '../lib/store';

interface SiteHeaderProps {
  onOpenProfile: () => void;
}

export function SiteHeader({ onOpenProfile }: SiteHeaderProps) {
  const store = useStore();
  const { pathname } = useLocation();
  const student = getCurrentStudent();
  const classroom = getCurrentClassroom();
  const isTeacher = pathname.startsWith('/teacher');

  return (
    <header className="site-header">
      <div className="header-inner">
        <Link to="/" className="brand" aria-label="Oral Buddy home">
          <span className="brand-mark" aria-hidden="true">
            <span>🌿</span>
            <span className="brand-spark">✦</span>
          </span>
          <span className="brand-copy">
            <span className="brand-name">Oral Buddy</span>
            <span className="brand-sub">Learn out loud with Tara</span>
          </span>
        </Link>

        <nav className="main-nav" aria-label="Main navigation">
          <Link to="/" className={`nav-link ${!isTeacher ? 'is-active' : ''}`}>
            <Home size={17} aria-hidden="true" />
            <span>Learn</span>
          </Link>
          <Link to="/teacher" className={`nav-link ${isTeacher ? 'is-active' : ''}`}>
            <GraduationCap size={18} aria-hidden="true" />
            <span>Teacher studio</span>
          </Link>
        </nav>

        <div className="header-account">
          <span className="xp-chip" title="Experience points">
            <Sparkles size={15} aria-hidden="true" />
            {store.profile.xp} XP
          </span>
          <button
            type="button"
            className="profile-button"
            onClick={onOpenProfile}
            aria-label={`Profile and settings for ${student.name}`}
          >
            <span className="avatar avatar-small avatar-teal">{student.name.slice(0, 1)}</span>
            <span className="profile-button-copy">
              <strong>{student.name}</strong>
              <small>{classroom?.name ?? 'Class 7'}</small>
            </span>
            <UserRound size={17} className="profile-icon" aria-hidden="true" />
          </button>
        </div>
      </div>
    </header>
  );
}

export function SiteFooter() {
  return (
    <footer className="site-footer">
      <div className="footer-inner">
        <div className="footer-brand">
          <BookOpenCheck size={18} aria-hidden="true" />
          <span>Oral Buddy is a one-browser demo. Aarav and Meera share this saved space.</span>
        </div>
        <p>
          Answers and classes stay in this browser only. No account, no cloud, no real teacher
          notification.
        </p>
      </div>
    </footer>
  );
}
