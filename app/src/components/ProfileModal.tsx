import { useState } from 'react';
import { GraduationCap, Home, RotateCcw, Volume2 } from 'lucide-react';
import { Modal } from './Modal';
import { Link, navigate } from '../lib/router';
import {
  getCurrentClassroom,
  getCurrentStudent,
  resetDemo,
  updateProfile,
  useStore,
} from '../lib/store';
import { speakText, stopSpeaking } from '../lib/speech';
import { useToast } from './Toast';

interface ProfileModalProps {
  open: boolean;
  onClose: () => void;
}

export function ProfileModal({ open, onClose }: ProfileModalProps) {
  const store = useStore();
  const student = getCurrentStudent();
  const classroom = getCurrentClassroom();
  const toast = useToast();
  const [confirmReset, setConfirmReset] = useState(false);

  function testVoice() {
    speakText(
      "Hello! I'm Tara. Take your time, and answer in any language you like.",
      'en',
      store.profile.voiceRate,
      () => undefined,
    );
    toast('Playing a short sample from Tara.', 'info');
  }

  return (
    <Modal
      open={open}
      onClose={() => {
        stopSpeaking();
        setConfirmReset(false);
        onClose();
      }}
      eyebrow="Profile & settings"
      title="This little learning space"
      size="md"
    >
      <div className="profile-hero">
        <span className="avatar avatar-large avatar-teal">{student.name.slice(0, 1)}</span>
        <div>
          <h3>{student.name}</h3>
          <p className="muted">
            {classroom?.name ?? 'Class 7'} · {classroom?.subject ?? 'Science'} · {store.profile.streak}-day
            streak
          </p>
        </div>
        <span className="xp-badge">{store.profile.xp} XP</span>
      </div>

      <div className="settings-list">
        <div className="setting-row">
          <div>
            <strong>Auto-listen after Tara reads</strong>
            <p className="muted">The mic opens only after she has finished speaking.</p>
          </div>
          <label className="switch">
            <input
              type="checkbox"
              checked={store.profile.autoListen}
              onChange={(event) => {
                updateProfile({ autoListen: event.target.checked });
                toast(
                  event.target.checked
                    ? 'Auto-listen is on for new questions.'
                    : 'Auto-listen is off. You stay in control of the mic.',
                );
              }}
            />
            <span className="switch-track" aria-hidden="true" />
            <span className="sr-only">Auto-listen</span>
          </label>
        </div>

        <div className="setting-row setting-row-column">
          <div className="setting-inline">
            <div>
              <strong>Tara&apos;s speaking speed</strong>
              <p className="muted">A slow, clear voice helps in a noisy room.</p>
            </div>
            <span className="speed-label">{store.profile.voiceRate.toFixed(2)}×</span>
          </div>
          <div className="range-row">
            <input
              type="range"
              min="0.75"
              max="1.1"
              step="0.05"
              value={store.profile.voiceRate}
              onChange={(event) => updateProfile({ voiceRate: Number(event.target.value) })}
              aria-label="Tara's speaking speed"
            />
            <button type="button" className="button button-ghost button-small" onClick={testVoice}>
              <Volume2 size={16} /> Test voice
            </button>
          </div>
        </div>

        <div className="setting-row">
          <div>
            <strong>Teacher view</strong>
            <p className="muted">Meera sees submissions in this same browser.</p>
          </div>
          <Link
            to="/teacher"
            className="button button-secondary button-small"
            onClick={() => {
              stopSpeaking();
              onClose();
            }}
          >
            <GraduationCap size={16} /> Open studio
          </Link>
        </div>
      </div>

      <div className="single-browser-note">
        <strong>Honest note</strong>
        <p>
          This is a prototype, not a school system. Nothing is sent to a real teacher. Meera is a
          second view of the same saved browser data.
        </p>
      </div>

      <div className="profile-actions">
        <Link
          to="/"
          className="text-link"
          onClick={() => {
            stopSpeaking();
            onClose();
          }}
        >
          <Home size={16} /> Back to Aarav's home
        </Link>
        {!confirmReset ? (
          <button type="button" className="text-button danger-text" onClick={() => setConfirmReset(true)}>
            <RotateCcw size={15} /> Reset demo data
          </button>
        ) : (
          <span className="inline-confirm">
            <span>Reset classes and reports?</span>
            <button
              type="button"
              className="button button-danger button-small"
              onClick={() => {
                stopSpeaking();
                resetDemo();
                setConfirmReset(false);
                navigate('/');
                toast('Demo data has been reset.', 'info');
              }}
            >
              Yes, reset
            </button>
            <button
              type="button"
              className="button button-ghost button-small"
              onClick={() => setConfirmReset(false)}
            >
              Keep
            </button>
          </span>
        )}
      </div>
    </Modal>
  );
}
