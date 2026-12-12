import { messageOf } from '../lib/errors';
import { useRef, useState } from 'react';
import { ArrowRight, Flame, GraduationCap, Loader2, Mic, Sprout } from 'lucide-react';
import { useAuth } from '../lib/auth';
import { readPendingJoin } from '../lib/join';
import { Link, navigate } from '../lib/router';
import { BrandMark } from '../components/BrandMark';
import { InstallApp } from '../components/InstallApp';

// Demo credentials are a local convenience, not a production feature. Vite
// replaces import.meta.env.DEV at build time, so the accounts and the
// auto-submit buttons are removed from a production bundle.
const DEMO_ENABLED = import.meta.env.DEV;
const DEMO_ACCOUNTS = DEMO_ENABLED
  ? [
      {
        label: 'Aryan · Class 7',
        email: 'aryan@mysenpai.app',
        password: 'mysenpai123',
        role: 'Student',
        icon: Mic,
      },
      {
        label: 'Meera · Teacher',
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

  return (
    <div className="auth-page">
      <section className="auth-story">
        <div className="auth-brand">
          <span className="brand-mark" aria-hidden="true">
            <BrandMark size={40} />
          </span>
          <span>
            <strong>MySenpai</strong>
            <small>Learn by saying it out loud</small>
          </span>
        </div>
        <p className="eyebrow">A voice-first study companion</p>
        <h1>
          The best way to learn is to <span className="highlighter">say it out loud.</span>
        </h1>
        <div className="auth-proof">
          <span>
            <Mic size={16} /> One question at a time
          </span>
          <span>
            <Sprout size={16} /> A nudge when you stall
          </span>
          <span>
            <Flame size={16} /> Streaks for showing up
          </span>
        </div>
      </section>

      <section className="auth-panel">
        <div className="auth-card">
          <p className="eyebrow">Welcome back</p>
          <h2>Start reciting</h2>
          <p className="muted">
            Sign in to pick up where you left off.
          </p>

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
              />
            </label>
            {error && (
              <p className="form-error" role="alert">
                {error}
              </p>
            )}
            <button type="submit" className="button button-primary button-full button-large" disabled={busy}>
              {busy ? <Loader2 size={19} className="spin" /> : <Mic size={19} />}
              {busy ? 'Opening your space…' : 'Sign in and speak'}
              {!busy && <ArrowRight size={18} />}
            </button>
          </form>

          <p className="auth-foot">
            New here? <Link to="/signup">Create an account</Link>
          </p>

          <InstallApp variant="login" />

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
                      <ArrowRight size={16} />
                    </button>
                  );
                })}
              </div>
            </>
          )}
        </div>
      </section>
    </div>
  );
}
