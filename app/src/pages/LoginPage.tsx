import { messageOf } from '../lib/errors';
import { useEffect, useRef, useState } from 'react';
import { useAuth } from '../lib/auth';
import { readPendingJoin } from '../lib/join';
import { Link, navigate } from '../lib/router';
import { AuthStoryPanel } from '../components/AuthStoryPanel';
import { BrandLockup } from '../components/BrandLockup';

// A1 (student-screens.md) / X-01 (stitch-global.md): empty fields on first
// load, one gold Sign in, then the join and create-account links and the
// footnote. Nothing else — no demo rows, no install prompt.
// Below 1024px one 380px column on paper; at desktop a story panel sits
// left of the same form column. One gold action either way.
export function LoginPage() {
  const { signIn } = useAuth();
  // The fields are uncontrolled on purpose. A login form only needs their
  // value when it submits; keeping React out of the input while the phone's
  // IME composes a word means React can never rewrite the field mid-word and
  // make the keyboard close. `canSubmit` only mirrors filled/not-filled so
  // the button can stay quiet-outlined until both fields have text (A1
  // disabled state); it never writes back into a field.
  const emailRef = useRef<HTMLInputElement>(null);
  const passwordRef = useRef<HTMLInputElement>(null);
  const formRef = useRef<HTMLFormElement>(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [slow, setSlow] = useState(false);
  const [canSubmit, setCanSubmit] = useState(false);

  function syncCanSubmit() {
    const ready =
      (emailRef.current?.value.trim() ?? '') !== '' &&
      (passwordRef.current?.value ?? '') !== '';
    setCanSubmit((current) => (current === ready ? current : ready));
  }

  // Autofill path (saved passwords, password managers): some browsers and
  // managers fill the fields with a native `change` — or no event at all —
  // instead of `input`, so a React `onInput` alone can leave the button
  // disabled under visibly filled fields. Native listeners on the form
  // catch both events, and the mount sync covers values restored before
  // this component attached.
  useEffect(() => {
    const form = formRef.current;
    if (!form) return;
    form.addEventListener('input', syncCanSubmit);
    form.addEventListener('change', syncCanSubmit);
    syncCanSubmit();
    return () => {
      form.removeEventListener('input', syncCanSubmit);
      form.removeEventListener('change', syncCanSubmit);
    };
    // syncCanSubmit reads only refs and setState; attach once.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function submit() {
    const email = (emailRef.current?.value ?? '').trim();
    const password = passwordRef.current?.value ?? '';
    setBusy(true);
    setError('');
    setSlow(false);
    // A1 loading state: after 12s, say the wait is long instead of spinning.
    const slowTimer = window.setTimeout(() => setSlow(true), 12_000);
    try {
      await signIn(email, password);
      navigate(readPendingJoin() ? '/join' : '/', { replace: true });
    } catch (err) {
      setError(messageOf(err, 'Could not sign in.'));
    } finally {
      window.clearTimeout(slowTimer);
      setSlow(false);
      setBusy(false);
    }
  }

  return (
    <div className="ink-auth-page ink-auth-split">
      <AuthStoryPanel />
      <div className="ink-auth-form-column">
        <BrandLockup className="ink-auth-brand ink-auth-form-mark" />
        <h1 className="ink-auth-title">Sign in</h1>
        <p className="ink-auth-sub">Say the chapter out loud.</p>

        <section className="ink-card ink-auth-card">
          <form
            ref={formRef}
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
                autoComplete="email"
                inputMode="email"
                enterKeyHint="next"
                autoCapitalize="none"
                autoCorrect="off"
                spellCheck={false}
                autoFocus
                required
                disabled={busy}
              />
            </label>
            <label className="field">
              <span>Password</span>
              <input
                ref={passwordRef}
                type="password"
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
              <p className="ink-auth-error" role="alert">
                {error}
              </p>
            )}
            {!canSubmit && !busy && (
              <p className="ink-auth-reason" id="login-submit-reason">
                Enter both fields to sign in.
              </p>
            )}
            <button
              type="submit"
              className="ink-primary ink-auth-submit"
              disabled={busy || !canSubmit}
              aria-describedby={!canSubmit && !busy ? 'login-submit-reason' : undefined}
            >
              {busy ? 'Signing in…' : 'Sign in'}
            </button>
            {slow && (
              <p className="ink-auth-reason">This is taking long. Check your connection.</p>
            )}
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

        <p className="ink-auth-footnote">Your teacher can read your answers.</p>
      </div>
    </div>
  );
}
