import { messageOf } from '../lib/errors';
import { CLASS_LEVELS, DEFAULT_CLASS_LEVEL } from '../lib/classes';
import { PRIMARY_LANGUAGE_OPTIONS } from '../lib/languages';
import type { PrimaryLanguage } from '../lib/api';
import { useRef, useState } from 'react';
import { ArrowLeft, Loader2, Sprout } from 'lucide-react';
import { useAuth } from '../lib/auth';
import { readPendingJoin } from '../lib/join';
import { BrandMark } from '../components/BrandMark';
import { Link, navigate } from '../lib/router';

export function SignupPage() {
  const { signUp } = useAuth();
  // Uncontrolled text fields: React reads them once on submit, so it can
  // never rewrite them while the phone's IME composes a word (which can close
  // the on-screen keyboard).
  const nameRef = useRef<HTMLInputElement>(null);
  const emailRef = useRef<HTMLInputElement>(null);
  const passwordRef = useRef<HTMLInputElement>(null);
  const [role, setRole] = useState<'student' | 'teacher'>('student');
  const [classLevel, setClassLevel] = useState(DEFAULT_CLASS_LEVEL);
  const [primaryLanguage, setPrimaryLanguage] = useState<PrimaryLanguage>('en');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  async function submit() {
    const name = nameRef.current?.value ?? '';
    const email = (emailRef.current?.value ?? '').trim();
    const password = passwordRef.current?.value ?? '';
    setBusy(true);
    setError('');
    try {
      const user = await signUp({
        name,
        email,
        password,
        role,
        class_level: role === 'student' ? classLevel : null,
        primary_language: role === 'student' ? primaryLanguage : null,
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
        messageOf(err, 'Could not create your account.'),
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
              <BrandMark size={40} />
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
                ref={nameRef}
                type="text"
                autoComplete="name"
                enterKeyHint="next"
                maxLength={120}
                required
              />
            </label>

            <label className="field">
              <span>Email</span>
              <input
                ref={emailRef}
                type="email"
                autoComplete="email"
                inputMode="email"
                enterKeyHint="next"
                autoCapitalize="none"
                autoCorrect="off"
                spellCheck={false}
                required
              />
            </label>

            <label className="field">
              <span>Password</span>
              <input
                ref={passwordRef}
                type="password"
                autoComplete="new-password"
                enterKeyHint="done"
                autoCapitalize="none"
                autoCorrect="off"
                spellCheck={false}
                minLength={8}
                required
              />
              <small className="field-hint">At least 8 characters.</small>
            </label>

            {role === 'student' && (
              <>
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

                <label className="field">
                  <span>App language</span>
                  <select
                    value={primaryLanguage}
                    onChange={(event) =>
                      setPrimaryLanguage(event.target.value as PrimaryLanguage)
                    }
                  >
                    {PRIMARY_LANGUAGE_OPTIONS.map((option) => (
                      <option key={option.value} value={option.value}>
                        {option.nativeLabel}
                      </option>
                    ))}
                  </select>
                  <small className="field-hint">
                    This changes the buttons and labels you see.
                  </small>
                </label>
              </>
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
