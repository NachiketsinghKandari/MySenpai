import { BookOpen, Mic } from 'lucide-react';
import { Link } from '../lib/router';

export function ChapterModes({
  chapterId,
  active,
}: {
  chapterId: string;
  active: 'learn' | 'practice';
}) {
  return (
    <nav className="chapter-modes" aria-label="Chapter mode">
      <Link
        to={`/learn/${chapterId}`}
        className={`chapter-mode ${active === 'learn' ? 'is-active' : ''}`}
        aria-current={active === 'learn' ? 'page' : undefined}
      >
        <BookOpen size={16} aria-hidden="true" />
        Learn
      </Link>
      <Link
        to={`/recite/${chapterId}`}
        className={`chapter-mode ${active === 'practice' ? 'is-active' : ''}`}
        aria-current={active === 'practice' ? 'page' : undefined}
      >
        <Mic size={16} aria-hidden="true" />
        Practice
      </Link>
    </nav>
  );
}
