import type { TeacherAssignmentSummary } from '../lib/api';
import { ChevronDown } from 'lucide-react';
import { Modal } from './Modal';

interface AssignmentEditModalProps {
  assignment: TeacherAssignmentSummary | null;
  title: string;
  dueDate: string;
  active: boolean;
  busy: boolean;
  error: string;
  onTitleChange: (value: string) => void;
  onDueDateChange: (value: string) => void;
  onActiveChange: (value: boolean) => void;
  onClose: () => void;
  onSave: () => void;
}

/** Edit one assignment's title, due date, and open/closed state (S4). */
export function AssignmentEditModal({
  assignment,
  title,
  dueDate,
  active,
  busy,
  error,
  onTitleChange,
  onDueDateChange,
  onActiveChange,
  onClose,
  onSave,
}: AssignmentEditModalProps) {
  return (
    <Modal
      open={assignment !== null}
      onClose={onClose}
      title="Edit assignment"
      footer={
        <>
          <button
            type="button"
            className="button button-ghost"
            onClick={onClose}
            disabled={busy}
          >
            Cancel
          </button>
          <button
            type="button"
            className="button button-primary"
            onClick={onSave}
            disabled={busy || !title.trim()}
          >
            {busy ? 'Saving…' : 'Save assignment'}
          </button>
        </>
      }
    >
      <div className="modal-form">
        <p className="muted small-note">
          {assignment?.chapter_title}. Closing an assignment never deletes
          submitted work.
        </p>
        <label className="field">
          <span>Title</span>
          <input
            type="text"
            value={title}
            onChange={(event) => onTitleChange(event.target.value)}
            maxLength={180}
            disabled={busy}
          />
        </label>
        <label className="field">
          <span>Due date (optional)</span>
          <input
            type="date"
            value={dueDate}
            onChange={(event) => onDueDateChange(event.target.value)}
            disabled={busy}
          />
        </label>
        <label className="field">
          <span>Status</span>
          <span className="ink-select-wrap">
            <select className="ink-select"
            value={active ? 'open' : 'closed'}
            onChange={(event) => onActiveChange(event.target.value === 'open')}
            disabled={busy}
          >
            <option value="open">Open</option>
            <option value="closed">Closed</option>
          </select>
            <ChevronDown size={16} aria-hidden="true" className="ink-select-chevron" />
          </span>
        </label>
        {error && (
          <p className="form-error" role="alert">
            {error}
          </p>
        )}
      </div>
    </Modal>
  );
}
