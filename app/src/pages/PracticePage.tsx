import { useState } from 'react';
import {
  ArrowLeft,
  ArrowRight,
  BookOpen,
  Check,
  ChevronRight,
  Headphones,
  Info,
  Languages,
  Mic,
  MicOff,
  ShieldCheck,
  Sparkles,
  Volume2,
} from 'lucide-react';
import { useStore, getActiveAttempt, getMaterial, createAttempt } from '../lib/store';
import { Link, navigate, useLocation } from '../lib/router';
import { getAssignment } from '../lib/routeHelpers';
import {
  isSpeechSupported,
  isTtsSupported,
  languageLabel,
  requestMicrophoneAccess,
  speakText,
} from '../lib/speech';
import type { AnswerLanguage, Question } from '../types';
import { TaraAvatar } from '../components/TaraAvatar';

type MicState =
  | { status: 'idle' }
  | { status: 'checking' }
  | { status: 'ready' }
  | { status: 'error'; message: string };

const LANGUAGE_OPTIONS: Array<{
  value: AnswerLanguage;
  native: string;
  label: string;
  helper: string;
  tone: string;
}> = [
  { value: 'en', native: 'A', label: 'English', helper: 'Question and answer in English', tone: 'teal' },
  { value: 'hi', native: 'अ', label: 'हिन्दी', helper: 'सवाल और जवाब हिन्दी में', tone: 'amber' },
  { value: 'hinglish', native: 'H', label: 'Hinglish', helper: 'Sawal aur jawab Hinglish mein', tone: 'coral' },
  { value: 'mr', native: 'म', label: 'मराठी', helper: 'Answer only · question stays English', tone: 'sage' },
  { value: 'kn', native: 'ಕ', label: 'ಕನ್ನಡ', helper: 'Answer only · question stays English', tone: 'teal' },
];

function countChoices(questionCount: number): number[] {
  if (questionCount === 6) return [4, 5, 6];
  const choices = [4, Math.min(6, questionCount), questionCount];
  return Array.from(new Set(choices)).sort((a, b) => a - b);
}

export function PracticePage() {
  const store = useStore();
  const { query } = useLocation();
  const materialId = query.get('material') ?? 'nutrition-in-plants';
  const assignmentId = query.get('assignment');
  const material = getMaterial(materialId);
  const assignment = getAssignment(assignmentId);
  const isSeed = material?.source === 'seed';
  const [language, setLanguage] = useState<AnswerLanguage>('en');
  const [questionCount, setQuestionCount] = useState(material ? Math.min(4, material.questions.length) : 4);
  const [micState, setMicState] = useState<MicState>({ status: 'idle' });

  if (!material) {
    return (
      <section className="page narrow-page centered-empty">
        <span className="empty-illustration">🔎</span>
        <h1>Those notes are not here</h1>
        <p className="muted">
          The study card may have been reset. You can practise the demo chapter or upload notes again.
        </p>
        <div className="empty-actions">
          <Link to="/practice?material=nutrition-in-plants" className="button button-primary">
            Practise Nutrition in Plants
          </Link>
          <Link to="/upload" className="button button-secondary">
            Upload my notes
          </Link>
        </div>
      </section>
    );
  }

  const activeAttempt = getActiveAttempt(material.id);
  const choices = countChoices(material.questions.length);
  const selectedQuestions: Question[] = material.questions.slice(0, questionCount);
  const totalMarks = questionCount * 10;
  const questionLanguage = language === 'hi' ? 'hi' : language === 'hinglish' ? 'hinglish' : 'en';

  async function checkMic() {
    setMicState({ status: 'checking' });
    const result = await requestMicrophoneAccess();
    if (result.ok) {
      setMicState({ status: 'ready' });
      if (isTtsSupported()) {
        speakText(
          questionLanguage === 'hi'
            ? 'माइक तैयार है। चलो शुरू करें।'
            : questionLanguage === 'hinglish'
              ? 'Mic ready hai. Chalo shuru karein.'
              : 'Your mic is ready. Let us begin.',
          language,
          store.profile.voiceRate,
        );
      }
    } else {
      setMicState({ status: 'error', message: result.message });
    }
  }

  function startExam() {
    const attempt = createAttempt(
      material!,
      selectedQuestions.map((question) => question.id),
      questionLanguage,
      language,
      assignment?.id ?? null,
    );
    navigate(`/exam/${material!.id}?attempt=${attempt.id}`);
  }

  return (
    <div className="page practice-page">
      <Link to="/" className="back-link">
        <ArrowLeft size={17} /> Back home
      </Link>

      <div className="practice-layout">
        <section className="practice-main">
          {assignment && (
            <div className="assignment-context">
              <span className="context-dot" /> Assignment from Meera · {assignment.title}
            </div>
          )}
          <div className="practice-title-block">
            <div className="chapter-medallion" aria-hidden="true">
              {material.emoji}
            </div>
            <div>
              <div className="card-kicker">
                <span>{material.classLevel}</span>
                <span className="dot" />
                <span>{material.subject}</span>
                {material.source === 'upload' && <span className="chapter-pill">My upload</span>}
              </div>
              <h1>{material.title}</h1>
              <p className="practice-summary">{material.summary}</p>
            </div>
          </div>

          <div className="tara-setup-card">
            <TaraAvatar size="small" />
            <div>
              <p className="eyebrow">Tara will guide you</p>
              <p>
                I&apos;ll ask one question at a time. You can speak or type, ask for a hint, or skip
                and come back. Nothing is timed.
              </p>
            </div>
            <span className="setup-badge">
              <BookOpen size={15} /> {material.questions.length} in chapter
            </span>
          </div>

          <section className="setup-section" aria-labelledby="language-heading">
            <div className="section-heading-row">
              <div>
                <p className="eyebrow">
                  <Languages size={15} /> Step 1
                </p>
                <h2 id="language-heading">How should we talk?</h2>
              </div>
              <span className="soft-note">Answer languages accepted</span>
            </div>
            {isSeed ? (
              <>
                <div className="language-grid">
                  {LANGUAGE_OPTIONS.map((option) => (
                    <button
                      key={option.value}
                      type="button"
                      className={`language-option ${language === option.value ? 'is-selected' : ''}`}
                      onClick={() => {
                        setLanguage(option.value);
                        setMicState({ status: 'idle' });
                      }}
                      aria-pressed={language === option.value}
                    >
                      <span className={`language-letter tone-${option.tone}`}>{option.native}</span>
                      <span className="language-copy">
                        <strong>{option.label}</strong>
                        <small>{option.helper}</small>
                      </span>
                      {language === option.value && <Check size={18} className="choice-check" />}
                    </button>
                  ))}
                </div>
                <p className="helper-line">
                  {language === 'mr' || language === 'kn' ? (
                    <>
                      <Info size={15} />
                      The question stays in English. You may answer in {languageLabel(language)},
                      Hindi, Hinglish or English; the grader understands all of them.
                    </>
                  ) : (
                    <>
                      <Info size={15} />
                      The question, hint and examiner feedback change with this choice. You can still
                      answer in a different language.
                    </>
                  )}
                </p>
              </>
            ) : (
              <div className="upload-language-note">
                <span className="language-letter tone-teal">A</span>
                <div>
                  <strong>English study card</strong>
                  <p className="muted">
                    Uploaded notes use English prompts for now. You can still answer by speaking in
                    any language your browser understands.
                  </p>
                </div>
              </div>
            )}
          </section>

          <section className="setup-section" aria-labelledby="length-heading">
            <div className="section-heading-row">
              <div>
                <p className="eyebrow">
                  <Sparkles size={15} /> Step 2
                </p>
                <h2 id="length-heading">How much today?</h2>
              </div>
              <span className="soft-note">{totalMarks} marks</span>
            </div>
            <div className="choice-pills">
              {choices.map((count) => (
                <button
                  key={count}
                  type="button"
                  className={`choice-pill ${questionCount === count ? 'is-selected' : ''}`}
                  onClick={() => setQuestionCount(count)}
                  aria-pressed={questionCount === count}
                >
                  <strong>
                    {count} {count === 1 ? 'question' : 'questions'}
                  </strong>
                  <small>{count === material.questions.length ? 'Whole chapter' : 'A gentle start'}</small>
                </button>
              ))}
            </div>
            <div className="question-preview-list">
              {selectedQuestions.slice(0, 3).map((question, index) => (
                <div key={question.id} className="question-preview">
                  <span>{index + 1}</span>
                  <p>{question.prompt[questionLanguage] ?? question.prompt.en}</p>
                </div>
              ))}
              {questionCount > 3 && (
                <p className="more-questions">+ {questionCount - 3} more {questionCount - 3 === 1 ? 'question' : 'questions'}</p>
              )}
            </div>
          </section>

          <section className="setup-section" aria-labelledby="mic-heading">
            <div className="section-heading-row">
              <div>
                <p className="eyebrow">
                  <Headphones size={15} /> Step 3
                </p>
                <h2 id="mic-heading">Quick mic check</h2>
              </div>
              <span className="soft-note">Optional</span>
            </div>
            <div className={`mic-check-card mic-${micState.status}`}>
              <span className="mic-check-icon">
                {micState.status === 'error' ? <MicOff size={25} /> : <Mic size={25} />}
              </span>
              <div className="mic-check-copy">
                <strong>
                  {micState.status === 'ready'
                    ? 'Mic is ready!'
                    : micState.status === 'checking'
                      ? 'Asking the browser…'
                      : micState.status === 'error'
                        ? 'Typing is still fully open'
                        : 'Make sure Tara can hear you'}
                </strong>
                <p>
                  {micState.status === 'ready'
                    ? 'Tara will only open the mic when you tap Answer now.'
                    : micState.status === 'error'
                      ? micState.message
                      : isSpeechSupported()
                        ? 'This asks for mic permission once. You can skip it and type every answer.'
                        : 'Voice is not available in this browser. The typed path is ready.'}
                </p>
                {micState.status === 'error' && (
                  <p className="helper-line warning-line">
                    <ShieldCheck size={15} /> No repeated permission prompts. Your typed answers are
                    graded exactly the same way.
                  </p>
                )}
              </div>
              {micState.status !== 'ready' && (
                <button
                  type="button"
                  className="button button-secondary button-small"
                  onClick={checkMic}
                  disabled={micState.status === 'checking' || !isSpeechSupported()}
                >
                  <Mic size={16} />
                  {micState.status === 'checking' ? 'Checking…' : 'Check my mic'}
                </button>
              )}
              {micState.status === 'ready' && (
                <span className="ready-check">
                  <Check size={18} /> Ready
                </span>
              )}
            </div>
          </section>

          <div className="start-bar">
            <div>
              <p className="eyebrow">Ready when you are</p>
              <strong>
                {questionCount} questions · {totalMarks} marks
              </strong>
              <span className="start-bar-note">
                {isSeed && (language === 'mr' || language === 'kn')
                  ? 'English questions · answers in any language'
                  : `${languageLabel(language)} · can switch to English anytime`}
              </span>
            </div>
            <button type="button" className="button button-primary button-large" onClick={startExam}>
              <Mic size={20} /> Start speaking <ArrowRight size={18} />
            </button>
          </div>

          {activeAttempt && (
            <div className="resume-strip">
              <Info size={17} />
              <span>
                You have a test in progress with {activeAttempt.answers.length} answer
                {activeAttempt.answers.length === 1 ? '' : 's'} saved.
              </span>
              <Link to={`/exam/${material.id}?attempt=${activeAttempt.id}`} className="text-link">
                Continue it <ChevronRight size={15} />
              </Link>
            </div>
          )}
        </section>

        <aside className="practice-side">
          <article className="practice-side-card">
            <div className="side-card-heading">
              <div>
                <p className="eyebrow">Tara&apos;s notes</p>
                <h2>Big ideas to keep close</h2>
              </div>
              <Volume2 size={19} className="muted" />
            </div>
            <ol className="notes-list">
              {material.taraNotes.map((note, index) => (
                <li key={`${note}-${index}`}>
                  <span>{index + 1}</span>
                  <p>{note}</p>
                </li>
              ))}
            </ol>
            <p className="notes-footnote">
              These stay visible during the test. Looking at notes is part of learning.
            </p>
          </article>
          <article className="safe-card side-safe">
            <ShieldCheck size={22} />
            <div>
              <strong>How marking works</strong>
              <p>
                Ideas matter, not accent. If Tara mishears, you can fix the words before anything is
                marked.
              </p>
            </div>
          </article>
        </aside>
      </div>
    </div>
  );
}
