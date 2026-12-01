import { BookOpen, Mic } from 'lucide-react';
import { Link } from '../lib/router';
import { recitationCopy, type RecitationCopy } from '../lib/recitationCopy';

export function ChapterModes({
  chapterId,
  active,
  copy = recitationCopy('en'),
}: {
  chapterId: string;
  active: 'learn' | 'practice';
  copy?: RecitationCopy;
}) {
  return (
    <nav className="chapter-modes" aria-label={copy.chapterModeLabel}>
      <Link
        to={`/learn/${chapterId}`}
        className={`chapter-mode ${active === 'learn' ? 'is-active' : ''}`}
        aria-current={active === 'learn' ? 'page' : undefined}
      >
        <BookOpen size={16} aria-hidden="true" />
        {copy.readNav}
      </Link>
      <Link
        to={`/recite/${chapterId}`}
        className={`chapter-mode ${active === 'practice' ? 'is-active' : ''}`}
        aria-current={active === 'practice' ? 'page' : undefined}
      >
        <Mic size={16} aria-hidden="true" />
        {copy.practiceNav}
      </Link>
    </nav>
  );
}
