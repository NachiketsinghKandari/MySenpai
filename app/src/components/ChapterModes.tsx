import { useEffect } from 'react';
import { BookOpen, Mic } from 'lucide-react';
import { prefetchChapter, prefetchStudy } from '../lib/api';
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
  // The two tabs are separate routes with separate payloads. Warm the other
  // one while the child is reading or practising, so a tab switch is a cache
  // hit instead of a skeleton.
  useEffect(() => {
    // Let the visible page's own request start first; the sibling is only a
    // warm-up for the next tap.
    const timer = window.setTimeout(() => {
      if (active === 'learn') prefetchChapter(chapterId);
      else prefetchStudy(chapterId);
    }, 400);
    return () => window.clearTimeout(timer);
  }, [active, chapterId]);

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
