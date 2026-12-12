import { useEffect, useRef, useState } from 'react';
import { Loader2, Mic, Square } from 'lucide-react';
import { messageOf } from '../lib/errors';
import { asAnswerLanguage } from '../lib/languages';
import {
  applyEditByInstructionRequest,
  proposeEditByInstructionRequest,
  type ApiComparison,
  type ApiEditProposal,
  type ApiTeacherChapterQuestion,
} from '../lib/api';
import {
  createRecognizer,
  isSpeechSupported,
  type SpeechRecognitionLike,
} from '../lib/speech';

type PanelStatus = 'idle' | 'proposing' | 'proposal' | 'applying';
type InputKind = 'text' | 'dictated';

interface ProposalContext {
  instruction: string;
  inputKind: InputKind;
}

interface QuestionEditPanelProps {
  chapterId: string;
  question: ApiTeacherChapterQuestion;
  chapterLanguage: string;
  draftDirty: boolean;
  disabled: boolean;
  onApplied: (updated: ApiTeacherChapterQuestion) => void;
}

const MIC_ERRORS: Record<string, string> = {
  'not-allowed': 'The microphone is blocked. Type the instruction instead.',
  'no-speech': 'No speech was heard. Tap the mic again, or type instead.',
  'audio-capture': 'No microphone was found. Type the instruction instead.',
};

function samePoints(a: string[], b: string[]): boolean {
  return a.length === b.length && a.every((value, index) => value === b[index]);
}

function sameComparison(
  a: ApiComparison | null,
  b: ApiComparison | null,
): boolean {
  return JSON.stringify(a) === JSON.stringify(b);
}

function joinDictated(base: string, finals: string, interim: string): string {
  return [base.trim(), finals.trim(), interim.trim()].filter(Boolean).join(' ');
}

function ComparisonSides({ comparison }: { comparison: ApiComparison }) {
  return (
    <div className="review-compare">
      {(['left', 'right'] as const).map((side) => {
        const data = comparison[side];
        return (
          <div className="review-compare-side" key={side}>
            <p className="review-side-tag">
              {data.label || (side === 'left' ? 'Left' : 'Right')}
            </p>
            <ul className="learn-points">
              {data.points.map((point) => (
                <li key={point}>{point}</li>
              ))}
            </ul>
          </div>
        );
      })}
    </div>
  );
}

export function QuestionEditPanel({
  chapterId,
  question,
  chapterLanguage,
  draftDirty,
  disabled,
  onApplied,
}: QuestionEditPanelProps) {
  const [instruction, setInstruction] = useState('');
  const [dictated, setDictated] = useState(false);
  const [listening, setListening] = useState(false);
  const [micError, setMicError] = useState('');
  const [status, setStatus] = useState<PanelStatus>('idle');
  const [proposal, setProposal] = useState<ApiEditProposal | null>(null);
  const [proposalContext, setProposalContext] =
    useState<ProposalContext | null>(null);
  const [overrideOk, setOverrideOk] = useState(false);
  const [error, setError] = useState('');
  const [applied, setApplied] = useState(false);

  const recognizerRef = useRef<SpeechRecognitionLike | null>(null);
  const baseTextRef = useRef('');
  const finalsRef = useRef('');
  const dictatedValueRef = useRef('');
  const textareaRef = useRef<HTMLTextAreaElement | null>(null);
  const headingRef = useRef<HTMLHeadingElement | null>(null);

  const busy = status === 'proposing' || status === 'applying';
  const proposalShown = status === 'proposal' || status === 'applying';
  const inputLocked = draftDirty || disabled || busy || proposalShown;
  const speechSupported = isSpeechSupported();

  useEffect(() => {
    if (status === 'proposal') headingRef.current?.focus();
  }, [status, proposal]);

  useEffect(
    () => () => {
      recognizerRef.current?.abort();
      recognizerRef.current = null;
    },
    [],
  );

  function stopDictation() {
    recognizerRef.current?.stop();
    setListening(false);
  }

  function toggleDictation() {
    if (listening) {
      stopDictation();
      return;
    }
    const recognizer = createRecognizer(asAnswerLanguage(chapterLanguage));
    if (!recognizer) return;
    recognizerRef.current = recognizer;
    baseTextRef.current = instruction;
    finalsRef.current = '';
    setMicError('');
    const isCurrent = () => recognizerRef.current === recognizer;
    recognizer.onresult = (event) => {
      if (!isCurrent()) return;
      let interim = '';
      for (let i = event.resultIndex; i < event.results.length; i += 1) {
        const result = event.results[i];
        const transcript = result[0]?.transcript ?? '';
        if (result.isFinal) {
          finalsRef.current = `${finalsRef.current} ${transcript}`.trim();
        } else {
          interim += transcript;
        }
      }
      const value = joinDictated(baseTextRef.current, finalsRef.current, interim);
      dictatedValueRef.current = value;
      setDictated(true);
      setInstruction(value);
    };
    recognizer.onend = () => {
      if (!isCurrent()) return;
      setListening(false);
      recognizerRef.current = null;
    };
    recognizer.onerror = (event) => {
      if (!isCurrent()) return;
      if (event.error === 'aborted') return;
      setListening(false);
      setMicError(
        MIC_ERRORS[event.error] ??
          'Dictation is not available right now. Type the instruction instead.',
      );
    };
    recognizer.onstart = () => {
      if (isCurrent()) setListening(true);
    };
    recognizer.start();
  }

  function handleTyping(value: string) {
    setInstruction(value);
    setDictated(false);
    setApplied(false);
  }

  async function suggest() {
    if (inputLocked || !instruction.trim()) return;
    if (listening) stopDictation();
    const inputKind: InputKind =
      dictated && instruction === dictatedValueRef.current ? 'dictated' : 'text';
    setStatus('proposing');
    setError('');
    setApplied(false);
    try {
      const result = await proposeEditByInstructionRequest(chapterId, question.id, {
        instruction,
      });
      setProposal(result);
      setProposalContext({ instruction, inputKind });
      setOverrideOk(false);
      setStatus('proposal');
    } catch (err) {
      setStatus('idle');
      setError(
        messageOf(
          err,
          'Could not write a suggestion. Type the change yourself instead.',
        ),
      );
    }
  }

  async function applySuggestion() {
    if (!proposal || !proposalContext || status !== 'proposal') return;
    if (proposal.override_required && !overrideOk) return;
    setStatus('applying');
    setError('');
    try {
      const updated = await applyEditByInstructionRequest(chapterId, question.id, {
        proposal: proposal.proposal,
        instruction: proposalContext.instruction,
        input_kind: proposalContext.inputKind,
        answer_override: overrideOk,
        base_fingerprint: proposal.base_fingerprint,
      });
      setProposal(null);
      setProposalContext(null);
      setOverrideOk(false);
      setInstruction('');
      setDictated(false);
      dictatedValueRef.current = '';
      setStatus('idle');
      setApplied(true);
      onApplied(updated);
      textareaRef.current?.focus();
    } catch (err) {
      setStatus('proposal');
      setError(
        messageOf(err, 'Could not apply the suggestion. Nothing was saved.'),
      );
    }
  }

  function discardSuggestion() {
    setProposal(null);
    setProposalContext(null);
    setOverrideOk(false);
    setStatus('idle');
    textareaRef.current?.focus();
  }

  const proposed = proposal?.proposal;
  const promptChanged = Boolean(proposed && proposed.prompt !== question.prompt);
  const answerChanged = Boolean(proposed && proposed.answer !== question.answer);
  const pointsChanged = Boolean(
    proposed && !samePoints(proposed.key_points, question.key_points),
  );
  const comparisonChanged = Boolean(
    proposed && !sameComparison(proposed.comparison, question.comparison),
  );
  const noChange = Boolean(
    proposed && !promptChanged && !answerChanged && !pointsChanged && !comparisonChanged,
  );

  return (
    <section className="teacher-edit-panel" aria-label="Change with an instruction">
      <h3>Change with an instruction</h3>
      {draftDirty && (
        <p className="teacher-edit-status" role="status">
          Save your changes to this question first. Suggestions use the saved
          question.
        </p>
      )}
      <label className="field review-field">
        <span>Instruction</span>
        <textarea
          ref={textareaRef}
          value={instruction}
          onChange={(event) => handleTyping(event.target.value)}
          placeholder="Make the answer shorter."
          aria-label="Instruction"
          rows={2}
          disabled={inputLocked}
        />
      </label>
      {listening && (
        <p className="teacher-edit-status" role="status">
          Listening. Tap the mic to stop.
        </p>
      )}
      {micError && (
        <p className="teacher-edit-status" role="alert">
          {micError}
        </p>
      )}
      <div className="teacher-edit-actions">
        {speechSupported && (
          <button
            type="button"
            className="button button-ghost teacher-edit-mic"
            onClick={toggleDictation}
            disabled={inputLocked && !listening}
            aria-label={listening ? 'Stop dictation' : 'Dictate the instruction'}
          >
            {listening ? (
              <Square size={18} aria-hidden="true" />
            ) : (
              <Mic size={18} aria-hidden="true" />
            )}
          </button>
        )}
        {!proposalShown && (
          <button
            type="button"
            className="button button-secondary button-small"
            onClick={() => void suggest()}
            disabled={inputLocked || !instruction.trim()}
          >
            {status === 'proposing' ? (
              <>
                <Loader2 size={16} className="spin" aria-hidden="true" />
                Writing a suggestion…
              </>
            ) : (
              'Suggest an edit'
            )}
          </button>
        )}
      </div>

      {proposal && proposed && (
        <div className="teacher-edit-proposal">
          <h4 tabIndex={-1} ref={headingRef}>
            Suggested change
          </h4>
          {noChange ? (
            <p>The suggestion matches the saved question. Nothing to apply.</p>
          ) : (
            <>
              {promptChanged && (
                <div>
                  <p>Question</p>
                  <p className="teacher-edit-current">Current</p>
                  <p>{question.prompt}</p>
                  <p>Suggested</p>
                  <p>{proposed.prompt}</p>
                </div>
              )}
              {answerChanged && (
                <div>
                  <p>Answer</p>
                  <p className="teacher-edit-current">Current</p>
                  <p>{question.answer}</p>
                  <p>Suggested</p>
                  <p>{proposed.answer}</p>
                </div>
              )}
              {pointsChanged && (
                <div>
                  <p>Key points</p>
                  <p className="teacher-edit-current">Current</p>
                  <ul className="learn-points">
                    {question.key_points.map((point) => (
                      <li key={point}>{point}</li>
                    ))}
                  </ul>
                  <p>Suggested</p>
                  <ul className="learn-points">
                    {proposed.key_points.map((point) => (
                      <li key={point}>{point}</li>
                    ))}
                  </ul>
                </div>
              )}
              {comparisonChanged && (
                <div>
                  <p>Comparison</p>
                  {question.comparison && (
                    <>
                      <p className="teacher-edit-current">Current</p>
                      <ComparisonSides comparison={question.comparison} />
                    </>
                  )}
                  {proposed.comparison && (
                    <>
                      <p>Suggested</p>
                      <ComparisonSides comparison={proposed.comparison} />
                    </>
                  )}
                </div>
              )}
            </>
          )}
          {proposal.would_clear_traps && !noChange && (
            <p>
              Applying this suggestion clears the saved traps and follow-up for
              this question.
            </p>
          )}
          {proposal.override_required && (
            <div>
              <p>
                This suggestion adds new wording that is not in the saved
                answer.
              </p>
              <p>New wording:</p>
              <ul>
                {proposal.unsupported_sentences.map((sentence) => (
                  <li key={sentence}>{sentence}</li>
                ))}
              </ul>
              <label className="teacher-edit-override-row">
                <input
                  type="checkbox"
                  checked={overrideOk}
                  onChange={(event) => setOverrideOk(event.target.checked)}
                  disabled={status === 'applying'}
                />
                <span>Use this wording anyway</span>
              </label>
            </div>
          )}
          <div className="teacher-edit-actions">
            {!noChange && (
              <button
                type="button"
                className="button button-secondary button-small"
                onClick={() => void applySuggestion()}
                disabled={
                  status === 'applying' ||
                  (proposal.override_required && !overrideOk)
                }
              >
                {status === 'applying' ? (
                  <>
                    <Loader2 size={16} className="spin" aria-hidden="true" />
                    Applying…
                  </>
                ) : (
                  'Apply suggestion'
                )}
              </button>
            )}
            <button
              type="button"
              className="button button-ghost button-small"
              onClick={discardSuggestion}
              disabled={status === 'applying'}
            >
              Discard suggestion
            </button>
          </div>
        </div>
      )}

      {error && (
        <p className="inline-error" role="alert">
          {error}
        </p>
      )}
      {applied && !proposal && (
        <p className="teacher-edit-status" role="status">
          Suggestion applied.
        </p>
      )}
    </section>
  );
}
