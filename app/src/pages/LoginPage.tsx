import { messageOf } from '../lib/errors';
import { useRef, useState } from 'react';
import { GraduationCap, Mic } from 'lucide-react';
import { useAuth } from '../lib/auth';
import { readPendingJoin } from '../lib/join';
import { Link, navigate } from '../lib/router';
import { AuthStoryPanel } from '../components/AuthStoryPanel';
import { BrandMark } from '../components/BrandMark';
import { InstallApp } from '../components/InstallApp';

// Demo credentials are a local convenience. Vite replaces import.meta.env.DEV
// at build time, so they always show in `vite dev`; a production bundle keeps
// them too unless VITE_SHOW_DEMO=false is set at build time (e.g. on Vercel).
const DEMO_ENABLED =
  import.meta.env.DEV || import.meta.env.VITE_SHOW_DEMO !== 'false';
const DEMO_ACCOUNTS = DEMO_ENABLED
  ? [
      {
        label: 'Aryan, Class 7',
        email: 'aryan@mysenpai.app',
        password: 'mysenpai123',
        role: 'Student',
        icon: Mic,
      },
      {
        label: 'Meera, Teacher',
        email: 'meera@mysenpai.app',
        password: 'mysenpai123',
        role: 'Teacher',
        icon: GraduationCap,
      },
    ]
  : [];
const DEMO_STUDENT = DEMO_ACCOUNTS[0];

export function LoginPage() {
  const { signIn } = useAuth();
  // The fields are uncontrolled on purpose. A login form only needs their
  // value when it submits; keeping React out of the input while the phone's
  // IME composes a word means React can never rewrite the field mid-word and
  // make the keyboard close.
  const emailRef = useRef<HTMLInputElement>(null);
  const passwordRef = useRef<HTMLInputElement>(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  async function submit(nextEmail?: string, nextPassword?: string) {
    const email = (nextEmail ?? emailRef.current?.value ?? '').trim();
    const password = nextPassword ?? passwordRef.current?.value ?? '';
    setBusy(true);
    setError('');
    try {
      await signIn(email, password);
      navigate(readPendingJoin() ? '/join' : '/', { replace: true });
    } catch (err) {
      setError(messageOf(err, 'Could not sign in.'));
    } finally {
      setBusy(false);
    }
  }

  // A1 (student-screens.md), amended 13 Dec (owner ruling, D24 amendment):
  // below 1024px one 380px column on paper; at desktop a story panel sits
  // left of the same form column. One gold action either way.
  return (
    <div className="ink-auth-page ink-auth-split">
      <AuthStoryPanel />
      <div className="ink-auth-form-column">
      <BrandMark size={28} className="ink-auth-form-mark" />
      <h1 className="ink-auth-title">Sign in</h1>
      <p className="ink-auth-sub">Say the chapter out loud.</p>

      <section className="ink-card ink-auth-card">
        <form
          onSubmit={(event) => {
            event.preventDefault();
            void submit();
          }}
        >
          <label className="field">
            <span>Email</span>
            <input
              ref={emailRef}
              type="email"
              defaultValue={DEMO_STUDENT?.email ?? ''}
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
              defaultValue={DEMO_STUDENT?.password ?? ''}
              autoComplete="current-password"
              enterKeyHint="go"
              autoCapitalize="none"
              autoCorrect="off"
              spellCheck={false}
              required
              disabled={busy}
            />
          </label>
          {error && (
            <p className="form-error" role="alert">
              {error}
            </p>
          )}
          <button type="submit" className="ink-primary ink-auth-submit" disabled={busy}>
            {busy ? 'Signing in…' : 'Sign in'}
          </button>
        </form>
      </section>

      <Link to="/join" className="ink-link">
        Join a class with a code
      </Link>
      <p className="ink-auth-new">
        New here?{' '}
        <Link to="/signup" className="ink-link ink-auth-inline-link">
          Create an account
        </Link>
      </p>

      <InstallApp variant="login" />

      <p className="ink-auth-footnote">Your teacher can read your answers.</p>

      {DEMO_ENABLED && (
        <>
          <div className="auth-divider">
            <span>or use a demo account</span>
          </div>
          <div className="demo-accounts">
            {DEMO_ACCOUNTS.map((account) => {
              const Icon = account.icon;
              return (
                <button
                  key={account.email}
                  type="button"
                  className="demo-account"
                  onClick={() => {
                    if (emailRef.current) emailRef.current.value = account.email;
                    if (passwordRef.current) passwordRef.current.value = account.password;
                    void submit(account.email, account.password);
                  }}
                  disabled={busy}
                >
                  <span
                    className={`demo-icon tone-${account.role === 'Teacher' ? 'amber' : 'teal'}`}
                  >
                    <Icon size={18} />
                  </span>
                  <span>
                    <strong>{account.label}</strong>
                    <small>{account.role} view</small>
                  </span>
                </button>
              );
            })}
          </div>
        </>
      )}
      </div>
    </div>
  );
}
