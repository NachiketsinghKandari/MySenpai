import { BrandLockup } from './BrandLockup';

// Desktop-only story panel for sign-in and sign-up (13 Dec owner ruling, D24
// amendment). Hidden below 1024px via .ink-auth-story in student-ink.css.
// No link or button: the form column owns the one gold action (D8).
export function AuthStoryPanel() {
  return (
    <aside className="ink-auth-story" aria-label="About Senpai">
      <BrandLockup className="ink-auth-brand" />
      <h2 className="ink-auth-story-title">
        Practise out loud, one question at a time.
      </h2>
      <p className="ink-auth-story-body">
        Your teacher sets the chapter. Senpai asks each question aloud,
        listens, and helps you finish the answer. You can type instead.
      </p>
    </aside>
  );
}
