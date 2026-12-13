import { ShieldCheck } from 'lucide-react';
import type { SttProvider, VoiceProvider } from '../lib/api';
import type { RecitationCopy } from '../lib/recitationCopy';
import { TUTOR_NAME } from '../lib/tutor';

/** Desktop side rail: tutor card and the no-exam-voice note. */
export function ReciteSideCards({
  copy,
  sttProvider,
  voiceProvider,
}: {
  copy: RecitationCopy;
  sttProvider: SttProvider;
  voiceProvider: VoiceProvider;
}) {
  return (
    <aside className="recite-side">
      <section className="recite-side-card personal-card">
        <p className="eyebrow">{copy.yourTutor}</p>
        <div className="recite-tutor-row">
          <div>
            <strong>{TUTOR_NAME}</strong>
            <p className="muted">{copy.tutorBlurb}</p>
          </div>
        </div>
        <p className="muted">
          {sttProvider === 'deepgram'
            ? copy.providerDeepgram
            : sttProvider === 'sarvam'
              ? copy.providerSarvamBoth
              : voiceProvider === 'sarvam'
                ? copy.providerSarvamVoice
                : copy.providerBrowser}
        </p>
      </section>

      <section className="safe-card">
        <span className="safe-icon">
          <ShieldCheck size={21} />
        </span>
        <div>
          <h3>{copy.noExamVoice}</h3>
          <p>{copy.noExamVoiceBody}</p>
        </div>
      </section>
    </aside>
  );
}
