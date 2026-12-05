import { useState } from 'react';
import { ArrowLeft, Loader2, Sprout } from 'lucide-react';
import { useAuth } from '../lib/auth';
import { readPendingJoin } from '../lib/join';
import { Link, navigate } from '../lib/router';

const CLASS_LEVELS = ['Class 6', 'Class 7', 'Class 8'];

export function SignupPage() {
  const { signUp } = useAuth();
  const [role, setRole] = useState<'student' | 'teacher'>('student');
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [classLevel, setClassLevel] = useState('Class 7');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  async function submit() {
    setBusy(true);
    setError('');
    try {
      const user = await signUp({
        name,
        email,
        password,
        role,
        class_level: role === 'student' ? classLevel : null,
      });
      navigate(
        user.role === 'teacher'
          ? '/teacher'
          : readPendingJoin()
            ? '/join'
            : '/',
        { replace: true },
      );
    } catch (err) {
      setError(
        err instanceof Error ? err.message : 'Could not create your account.',
      );
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="auth-page auth-page-single">
      <section className="auth-panel">
        <div className="auth-card">
          <div className="auth-brand">
            <span className="brand-mark" aria-hidden="true">
              <Sprout size={20} />
            </span>
            <span>
              <strong>MySenpai</strong>
              <small>Learn by saying it out loud</small>
            </span>
          </div>

          <h2>Make your account</h2>
          <p className="muted">
            One account. No marks, no timer.
          </p>

          <form
            onSubmit={(event) => {
              event.preventDefault();
              void submit();
            }}
          >
            <div className="role-choice" role="group" aria-label="Account type">
              <button
                type="button"
                aria-pressed={role === 'student'}
                onClick={() => setRole('student')}
                disabled={busy}
              >
                I'm a student
              </button>
              <button
                type="button"
                aria-pressed={role === 'teacher'}
                onClick={() => setRole('teacher')}
                disabled={busy}
              >
                I'm a teacher
              </button>
            </div>

            <label className="field">
              <span>Name</span>
              <input
                type="text"
                value={name}
                onChange={(event) => setName(event.target.value)}
                autoComplete="name"
                enterKeyHint="next"
                maxLength={120}
                required
              />
            </label>

            <label className="field">
              <span>Email</span>
              <input
                type="email"
                value={email}
                onChange={(event) => setEmail(event.target.value)}
                autoComplete="email"
                inputMode="email"
                enterKeyHint="next"
                autoCapitalize="none"
                required
              />
            </label>

            <label className="field">
              <span>Password</span>
              <input
                type="password"
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                autoComplete="new-password"
                enterKeyHint="done"
                minLength={8}
                required
              />
              <small className="field-hint">At least 8 characters.</small>
            </label>

            {role === 'student' && (
              <label className="field">
                <span>Class</span>
                <select
                  value={classLevel}
                  onChange={(event) => setClassLevel(event.target.value)}
                >
                  {CLASS_LEVELS.map((level) => (
                    <option key={level} value={level}>
                      {level}
                    </option>
                  ))}
                </select>
              </label>
            )}

            {error && (
              <p className="form-error" role="alert">
                {error}
              </p>
            )}

            <button
              type="submit"
              className="button button-primary button-full button-large"
              disabled={busy}
            >
              {busy ? <Loader2 size={19} className="spin" /> : <Sprout size={19} />}
              {busy ? 'Making your account…' : 'Create account'}
            </button>
          </form>

          <p className="auth-foot">
            <Link to="/login">
              <ArrowLeft size={15} /> I already have an account
            </Link>
          </p>
        </div>
      </section>
    </div>
  );
}
