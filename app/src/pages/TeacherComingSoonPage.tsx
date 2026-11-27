import { GraduationCap, School, Sparkles } from 'lucide-react';
import { useAuth } from '../lib/auth';

export function TeacherComingSoonPage() {
  const { user, signOut } = useAuth();
  return (
    <div className="page narrow-page teacher-soon-page">
      <span className="empty-illustration">
        <GraduationCap size={44} />
      </span>
      <p className="eyebrow">
        <Sparkles size={15} /> Teacher studio
      </p>
      <h1>Your classroom is the next piece.</h1>
      <p className="page-lead">
        Hi {user?.name ?? 'Meera'}. Student recitations are already saving to the shared database.
        Class rosters, assignments and session review are being wired next.
      </p>
      <div className="teacher-soon-card">
        <span className="summary-icon tone-amber">
          <School size={21} />
        </span>
        <div>
          <strong>7B Sunflowers</strong>
          <p className="muted">Join code SUN-7B-24 · Nutrition in Plants</p>
        </div>
      </div>
      <div className="empty-actions">
        <button type="button" className="button button-primary" onClick={signOut}>
          Sign out
        </button>
      </div>
      <p className="tiny-print">
        Signing in as Aryan opens the student recitation experience.
      </p>
    </div>
  );
}
