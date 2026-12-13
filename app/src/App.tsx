import { lazy, Suspense, useEffect } from 'react';
import { AppHeader } from './components/AppChrome';
import { ConfigNotice } from './components/ConfigNotice';
import { ToastProvider } from './components/Toast';
import { AuthProvider, useAuth } from './lib/auth';
import { Link, navigate, useLocation } from './lib/router';
import { recordRouteCommit } from './lib/perf';
import { primeVoices } from './lib/speech';
import { appHeightFromViewport, shouldUpdateAppHeight } from './lib/viewport';
import { readPendingJoin } from './lib/join';
import { parseReviewRouteParams } from './lib/reviewSession';
import { Home, Sprout } from 'lucide-react';

const LoginPage = lazy(() =>
  import('./pages/LoginPage').then((module) => ({ default: module.LoginPage })),
);
const SignupPage = lazy(() =>
  import('./pages/SignupPage').then((module) => ({ default: module.SignupPage })),
);
const JoinPage = lazy(() =>
  import('./pages/JoinPage').then((module) => ({ default: module.JoinPage })),
);
const StudentHomePage = lazy(() =>
  import('./pages/StudentHomePage').then((module) => ({
    default: module.StudentHomePage,
  })),
);
const LearnPage = lazy(() =>
  import('./pages/LearnPage').then((module) => ({ default: module.LearnPage })),
);
const RecitePage = lazy(() =>
  import('./pages/RecitePage').then((module) => ({ default: module.RecitePage })),
);
const SessionReportPage = lazy(() =>
  import('./pages/SessionReportPage').then((module) => ({
    default: module.SessionReportPage,
  })),
);
const ReviewPage = lazy(() =>
  import('./pages/ReviewPage').then((module) => ({
    default: module.ReviewPage,
  })),
);
const TeacherClassPage = lazy(() =>
  import('./pages/TeacherClassPage').then((module) => ({
    default: module.TeacherClassPage,
  })),
);
const TeacherChapterPage = lazy(() =>
  import('./pages/TeacherChapterPage').then((module) => ({
    default: module.TeacherChapterPage,
  })),
);
const TeacherSessionPage = lazy(() =>
  import('./pages/TeacherSessionPage').then((module) => ({
    default: module.TeacherSessionPage,
  })),
);
const TeacherStudioPage = lazy(() =>
  import('./pages/TeacherStudioPage').then((module) => ({
    default: module.TeacherStudioPage,
  })),
);
const TeacherStudentPage = lazy(() =>
  import('./pages/TeacherStudentPage').then((module) => ({
    default: module.TeacherStudentPage,
  })),
);
const UploadPage = lazy(() =>
  import('./pages/UploadPage').then((module) => ({ default: module.UploadPage })),
);

function LoadingScreen() {
  return (
    <div className="auth-page auth-loading">
      <div className="auth-loading-mark" aria-hidden="true">
        <Sprout size={30} />
      </div>
      <p className="eyebrow">MySenpai</p>
      <h1>Opening your space…</h1>
      <div className="skeleton skeleton-line" />
    </div>
  );
}

function NotFound() {
  return (
    <section className="page narrow-page centered-empty">
      <span className="empty-illustration" aria-hidden="true">
        <Sprout size={38} />
      </span>
      <h1>This path is not on our map</h1>
      <p className="muted">Taking you back home.</p>
      <Link to="/" className="button button-primary">
        <Home size={18} /> Go home
      </Link>
    </section>
  );
}

function RedirectTo({ to }: { to: string }) {
  useEffect(() => {
    navigate(to, { replace: true });
  }, [to]);
  return <LoadingScreen />;
}

function AppRoutes() {
  const { pathname, query } = useLocation();
  const { user, loading } = useAuth();

  useEffect(() => {
    primeVoices();
  }, []);

  useEffect(() => {
    recordRouteCommit(pathname);
  }, [pathname]);

  if (loading) return <LoadingScreen />;

  if (pathname === '/login') {
    return user ? <RedirectTo to="/" /> : <LoginPage />;
  }

  if (pathname === '/signup') {
    return user ? <RedirectTo to="/" /> : <SignupPage />;
  }

  const joinMatch = pathname.match(/^\/join(?:\/([^/]+))?$/);
  if (joinMatch) {
    return <JoinPage token={joinMatch[1] ? decodeURIComponent(joinMatch[1]) : undefined} />;
  }

  if (!user) {
    return <LoginPage />;
  }

  if ((pathname === '/' || pathname === '/home') && readPendingJoin()) {
    return <RedirectTo to="/join" />;
  }

  if (user.role === 'teacher') {
    if (pathname === '/' || pathname === '' || pathname === '/home') {
      return <RedirectTo to="/teacher" />;
    }

    const teacherClassMatch = pathname.match(/^\/teacher\/classes\/([^/]+)$/);
    const teacherChapterMatch = pathname.match(
      /^\/teacher\/chapters\/([^/]+)$/,
    );
    const teacherStudentMatch = pathname.match(
      /^\/teacher\/students\/([^/]+)$/,
    );
    const teacherSessionMatch = pathname.match(
      /^\/teacher\/sessions\/([^/]+)$/,
    );

    let teacherPage = <NotFound />;
    if (pathname === '/teacher') {
      teacherPage = <TeacherStudioPage />;
    } else if (pathname === '/teacher/upload') {
      teacherPage = <UploadPage />;
    } else if (teacherChapterMatch) {
      const chapterId = decodeURIComponent(teacherChapterMatch[1]);
      teacherPage = <TeacherChapterPage key={chapterId} chapterId={chapterId} />;
    } else if (teacherClassMatch) {
      const classId = decodeURIComponent(teacherClassMatch[1]);
      teacherPage = <TeacherClassPage key={classId} classId={classId} />;
    } else if (teacherStudentMatch) {
      const studentId = decodeURIComponent(teacherStudentMatch[1]);
      teacherPage = <TeacherStudentPage key={studentId} studentId={studentId} />;
    } else if (teacherSessionMatch) {
      const sessionId = decodeURIComponent(teacherSessionMatch[1]);
      teacherPage = <TeacherSessionPage key={sessionId} sessionId={sessionId} />;
    }

    return (
      <div className="app-shell">
        <a className="skip-link" href="#main-content">
          Skip to content
        </a>
        <AppHeader />
        <main id="main-content" className="page-main">
          {teacherPage}
        </main>
      </div>
    );
  }

  const reviewMatch = pathname === '/recite/review';
  const reciteMatch = pathname.match(/^\/recite\/([^/]+)$/);
  const learnMatch = pathname.match(/^\/learn\/([^/]+)$/);
  const summaryMatch = pathname.match(/^\/report\/session\/([^/]+)$/);

  if (pathname === '/') {
    return <RedirectTo to="/home" />;
  }

  let page = <NotFound />;
  if (pathname === '/home') {
    page = <StudentHomePage />;
  } else if (pathname === '/upload') {
    page = <UploadPage />;
  } else if (reviewMatch) {
    const review = parseReviewRouteParams(query);
    const key = `review-${review.sessionId ?? `${review.scope}-${review.scopeId}-${review.minutes}`}`;
    page = <RecitePage key={key} mode="review" review={review} />;
  } else if (reciteMatch) {
    const chapterId = decodeURIComponent(reciteMatch[1]);
    page = <RecitePage key={chapterId} chapterId={chapterId} />;
  } else if (learnMatch) {
    const chapterId = decodeURIComponent(learnMatch[1]);
    page = <LearnPage key={chapterId} chapterId={chapterId} />;
  } else if (summaryMatch) {
    const sessionId = decodeURIComponent(summaryMatch[1]);
    page = <SessionReportPage key={sessionId} sessionId={sessionId} />;
  } else if (pathname === '/review') {
    page = <ReviewPage />;
  }

  const immersive = Boolean(reviewMatch || reciteMatch || learnMatch);

  return (
    <div className={`app-shell ${immersive ? 'recite-shell' : ''}`}>
      <a className="skip-link" href="#main-content">
        Skip to content
      </a>
      {!immersive && <AppHeader />}
      <main id="main-content" className={immersive ? 'recite-main-shell' : 'page-main'}>
        {page}
      </main>
    </div>
  );
}

export default function App() {
  useEffect(() => {
    const root = document.documentElement;
    let applied = 0;
    let frame = 0;

    const apply = () => {
      frame = 0;
      const next = appHeightFromViewport(window.visualViewport, window.innerHeight);
      if (next === null || !shouldUpdateAppHeight(next, applied)) return;
      applied = next;
      root.style.setProperty('--app-height', `${applied}px`);
    };
    const schedule = () => {
      if (frame === 0) frame = window.requestAnimationFrame(apply);
    };

    apply();
    window.addEventListener('resize', schedule);
    window.addEventListener('orientationchange', schedule);
    const viewport = window.visualViewport;
    viewport?.addEventListener('resize', schedule);
    return () => {
      if (frame !== 0) window.cancelAnimationFrame(frame);
      window.removeEventListener('resize', schedule);
      window.removeEventListener('orientationchange', schedule);
      viewport?.removeEventListener('resize', schedule);
    };
  }, []);

  return (
    <AuthProvider>
      <ToastProvider>
        <ConfigNotice />
        <Suspense fallback={<LoadingScreen />}>
          <AppRoutes />
        </Suspense>
      </ToastProvider>
    </AuthProvider>
  );
}
