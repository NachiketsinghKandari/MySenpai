import { ShieldCheck } from 'lucide-react';
import { TaraAvatar } from '../components/TaraAvatar';
import { TUTOR_NAME } from '../lib/tutor';
import type { RecitationCopy } from '../lib/recitationCopy';
import type { SttProvider, VoiceProvider } from '../lib/api';

interface ReciteSideCardsProps {
  copy: RecitationCopy;
  isSpeaking: boolean;
  sttProvider: SttProvider;
  voiceProvider: VoiceProvider;
}

/** The live stage's side rail: who the tutor is, and the no-exam promise. */
export function ReciteSideCards({
  copy,
  isSpeaking,
  sttProvider,
  voiceProvider,
}: ReciteSideCardsProps) {
  return (
    <aside className="recite-side">
      <section className="recite-side-card personal-card">
        <p className="eyebrow">{copy.yourTutor}</p>
        <div className="recite-tutor-row">
          <TaraAvatar size="small" speaking={isSpeaking} />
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
