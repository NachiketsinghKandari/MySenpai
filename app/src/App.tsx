import { useEffect } from 'react';
import { AppHeader } from './components/AppChrome';
import { ConfigNotice } from './components/ConfigNotice';
import { ToastProvider } from './components/Toast';
import { AuthProvider, useAuth } from './lib/auth';
import { Link, navigate, useLocation } from './lib/router';
import { primeVoices } from './lib/speech';
import { appHeightFromViewport, shouldUpdateAppHeight } from './lib/viewport';
import { LoginPage } from './pages/LoginPage';
import { SignupPage } from './pages/SignupPage';
import { JoinPage } from './pages/JoinPage';
import { readPendingJoin } from './lib/join';
import { StudentHomePage } from './pages/StudentHomePage';
import { LearnPage } from './pages/LearnPage';
import { RecitePage } from './pages/RecitePage';
import { SessionReportPage } from './pages/SessionReportPage';
import { TeacherClassPage } from './pages/TeacherClassPage';
import { TeacherChapterPage } from './pages/TeacherChapterPage';
import { TeacherSessionPage } from './pages/TeacherSessionPage';
import { TeacherStudioPage } from './pages/TeacherStudioPage';
import { TeacherStudentPage } from './pages/TeacherStudentPage';
import { UploadPage } from './pages/UploadPage';
import { Home, Sprout } from 'lucide-react';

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
      <p className="muted">Tara is walking you back home.</p>
      <Link to="/" className="button button-primary">
        <Home size={18} /> Go home
      </Link>
    </section>
  );
}

function RedirectHome() {
  useEffect(() => {
    navigate('/', { replace: true });
  }, []);
  return <LoadingScreen />;
}

function RedirectTo({ to }: { to: string }) {
  useEffect(() => {
    navigate(to, { replace: true });
  }, [to]);
  return <LoadingScreen />;
}

function AppRoutes() {
  const { pathname } = useLocation();
  const { user, loading } = useAuth();

  useEffect(() => {
    primeVoices();
  }, []);

  if (loading) return <LoadingScreen />;

  if (pathname === '/login') {
    return user ? <RedirectHome /> : <LoginPage />;
  }

  if (pathname === '/signup') {
    return user ? <RedirectHome /> : <SignupPage />;
  }

  const joinMatch = pathname.match(/^\/join(?:\/([^/]+))?$/);
  if (joinMatch) {
    return <JoinPage token={joinMatch[1] ? decodeURIComponent(joinMatch[1]) : undefined} />;
  }

  if (!user) {
    return <LoginPage />;
  }

  if (pathname === '/' && readPendingJoin()) {
    return <RedirectTo to="/join" />;
  }

  if (user.role === 'teacher') {
    if (pathname === '/' || pathname === '') {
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
      teacherPage = (
        <TeacherChapterPage
          chapterId={decodeURIComponent(teacherChapterMatch[1])}
        />
      );
    } else if (teacherClassMatch) {
      teacherPage = (
        <TeacherClassPage classId={decodeURIComponent(teacherClassMatch[1])} />
      );
    } else if (teacherStudentMatch) {
      teacherPage = (
        <TeacherStudentPage
          studentId={decodeURIComponent(teacherStudentMatch[1])}
        />
      );
    } else if (teacherSessionMatch) {
      teacherPage = (
        <TeacherSessionPage
          sessionId={decodeURIComponent(teacherSessionMatch[1])}
        />
      );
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

  const reciteMatch = pathname.match(/^\/recite\/([^/]+)$/);
  const learnMatch = pathname.match(/^\/learn\/([^/]+)$/);
  const summaryMatch = pathname.match(/^\/report\/session\/([^/]+)$/);

  let page = <NotFound />;
  if (pathname === '/') {
    page = <StudentHomePage />;
  } else if (pathname === '/upload') {
    page = <UploadPage />;
  } else if (reciteMatch) {
    page = <RecitePage chapterId={decodeURIComponent(reciteMatch[1])} />;
  } else if (learnMatch) {
    page = <LearnPage chapterId={decodeURIComponent(learnMatch[1])} />;
  } else if (summaryMatch) {
    page = <SessionReportPage sessionId={decodeURIComponent(summaryMatch[1])} />;
  }

  const immersive = Boolean(reciteMatch || learnMatch);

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
        <AppRoutes />
      </ToastProvider>
    </AuthProvider>
  );
}
