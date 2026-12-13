import { messageOf } from '../lib/errors';
import { CLASS_LEVELS, DEFAULT_CLASS_LEVEL } from '../lib/classes';
import { PRIMARY_LANGUAGE_OPTIONS } from '../lib/languages';
import type { PrimaryLanguage } from '../lib/api';
import { useRef, useState } from 'react';
import { ChevronDown } from 'lucide-react';
import { useAuth } from '../lib/auth';
import { readPendingJoin } from '../lib/join';
import { AuthStoryPanel } from '../components/AuthStoryPanel';
import { BrandLockup } from '../components/BrandLockup';
import { Link, navigate } from '../lib/router';

// X-02 (stitch-global.md): name, email and password first, then the
// Student/Teacher segmented control, then one gold Create account. At
// desktop the same form sits beside the D24 story panel; below 1024px it is
// the single 380px column, form first.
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
    <div className="ink-auth-page ink-auth-split">
      <AuthStoryPanel />
      <div className="ink-auth-form-column">
        <BrandLockup className="ink-auth-brand ink-auth-form-mark" />
        <h1 className="ink-auth-title">Create your account</h1>
        <p className="ink-auth-sub">Your class code can be added later.</p>
        <section className="ink-card ink-auth-card">
          <form
            onSubmit={(event) => {
              event.preventDefault();
              void submit();
            }}
          >
            <label className="field">
              <span>Name</span>
              <input
                ref={nameRef}
                type="text"
                autoComplete="name"
                enterKeyHint="next"
                maxLength={120}
                autoFocus
                required
                disabled={busy}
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
                disabled={busy}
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
                disabled={busy}
              />
              <small className="field-hint">At least 8 characters.</small>
            </label>

            <div className="role-choice" role="group" aria-label="Account type">
              <button
                type="button"
                aria-pressed={role === 'student'}
                onClick={() => setRole('student')}
                disabled={busy}
              >
                Student
              </button>
              <button
                type="button"
                aria-pressed={role === 'teacher'}
                onClick={() => setRole('teacher')}
                disabled={busy}
              >
                Teacher
              </button>
            </div>

            {role === 'student' && (
              <>
                <label className="field">
                  <span>Class</span>
                  <span className="ink-select-wrap">
                    <select
                      className="ink-select"
                      value={classLevel}
                      disabled={busy}
                      onChange={(event) => setClassLevel(event.target.value)}
                    >
                      {CLASS_LEVELS.map((level) => (
                        <option key={level} value={level}>
                          {level}
                        </option>
                      ))}
                    </select>
                    <ChevronDown size={16} aria-hidden="true" className="ink-select-chevron" />
                  </span>
                </label>

                <label className="field">
                  <span>App language</span>
                  <span className="ink-select-wrap">
                    <select
                      className="ink-select"
                      value={primaryLanguage}
                      disabled={busy}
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
                    <ChevronDown size={16} aria-hidden="true" className="ink-select-chevron" />
                  </span>
                  <small className="field-hint">
                    This changes the chapter words you see.
                  </small>
                </label>
              </>
            )}

            {error && (
              <p className="ink-auth-error" role="alert">
                {error}
              </p>
            )}

            <button
              type="submit"
              className="ink-primary ink-auth-submit"
              disabled={busy}
            >
              {busy ? 'Creating your account…' : 'Create account'}
            </button>
          </form>
        </section>

        <p className="ink-auth-new">
          <Link to="/login" className="ink-link">
            I already have an account.
          </Link>
        </p>
      </div>
    </div>
  );
}
