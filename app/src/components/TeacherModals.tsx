import { useEffect, useId, useState } from 'react';
import { Plus, UsersRound } from 'lucide-react';
import { Modal } from './Modal';
import { useToast } from './Toast';
import {
  addClassroom,
  addStudent,
  assignMaterial,
  getStore,
  useStore,
} from '../lib/store';

interface CreateClassModalProps {
  open: boolean;
  onClose: () => void;
}

export function CreateClassModal({ open, onClose }: CreateClassModalProps) {
  const toast = useToast();
  const [name, setName] = useState('');
  const [className, setClassName] = useState('Class 6');
  const [subject, setSubject] = useState('Science');
  const [error, setError] = useState('');

  useEffect(() => {
    if (open) {
      setName('');
      setClassName('Class 6');
      setSubject('Science');
      setError('');
    }
  }, [open]);

  function submit(event: React.FormEvent) {
    event.preventDefault();
    if (!name.trim()) {
      setError('Give the class a name, for example “6A Marigolds”.');
      return;
    }
    const classroom = addClassroom(name.trim(), className, subject.trim() || 'Science');
    toast(`${classroom.name} created with a fresh join code.`);
    onClose();
  }

  return (
    <Modal
      open={open}
      onClose={onClose}
      eyebrow="New classroom"
      title="Create a class"
      footer={
        <>
          <button type="button" className="button button-secondary" onClick={onClose}>
            Cancel
          </button>
          <button type="submit" form="create-class-form" className="button button-primary">
            <Plus size={17} /> Create class
          </button>
        </>
      }
    >
      <form id="create-class-form" onSubmit={submit} className="form-stack">
        <label className="field">
          <span>Class name</span>
          <input
            value={name}
            onChange={(event) => {
              setName(event.target.value);
              setError('');
            }}
            placeholder="e.g. 6A Marigolds"
            autoFocus
          />
        </label>
        <div className="field-row">
          <label className="field">
            <span>Year group</span>
            <select value={className} onChange={(event) => setClassName(event.target.value)}>
              {Array.from({ length: 8 }, (_, index) => `Class ${index + 3}`).map((label) => (
                <option key={label}>{label}</option>
              ))}
            </select>
          </label>
          <label className="field">
            <span>Subject</span>
            <input
              value={subject}
              onChange={(event) => setSubject(event.target.value)}
              placeholder="Science"
            />
          </label>
        </div>
        {error && (
          <p className="form-error" role="alert">
            {error}
          </p>
        )}
        <p className="tiny-print">
          A join code is generated automatically. Students appear here only after you add them in
          this browser.
        </p>
      </form>
    </Modal>
  );
}

interface AddStudentModalProps {
  open: boolean;
  onClose: () => void;
  presetClassId?: string;
}

export function AddStudentModal({ open, onClose, presetClassId }: AddStudentModalProps) {
  const store = useStore();
  const toast = useToast();
  const [classroomId, setClassroomId] = useState(presetClassId ?? '');
  const [studentName, setStudentName] = useState('');
  const [error, setError] = useState('');

  useEffect(() => {
    if (open) {
      setClassroomId(presetClassId ?? store.classrooms[0]?.id ?? '');
      setStudentName('');
      setError('');
    }
    // Store only seeds the default class on open.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, presetClassId]);

  function submit(event: React.FormEvent) {
    event.preventDefault();
    if (!classroomId) {
      setError('Choose a class first.');
      return;
    }
    if (!studentName.trim()) {
      setError('Write the student’s name.');
      return;
    }
    const student = addStudent(classroomId, studentName);
    if (!student) {
      setError('That name could not be added. Try again.');
      return;
    }
    const classroom = getStore().classrooms.find((candidate) => candidate.id === classroomId);
    toast(`${student.name} added to ${classroom?.name ?? 'the class'}.`);
    onClose();
  }

  return (
    <Modal
      open={open}
      onClose={onClose}
      eyebrow="Roster"
      title="Add a student"
      footer={
        <>
          <button type="button" className="button button-secondary" onClick={onClose}>
            Cancel
          </button>
          <button type="submit" form="add-student-form" className="button button-primary">
            <UsersRound size={17} /> Add student
          </button>
        </>
      }
    >
      {store.classrooms.length === 0 ? (
        <div className="form-empty">
          <p>You need a class before adding a student. Create a class from the overview first.</p>
        </div>
      ) : (
        <form id="add-student-form" onSubmit={submit} className="form-stack">
          <label className="field">
            <span>Class</span>
            <select value={classroomId} onChange={(event) => setClassroomId(event.target.value)}>
              {store.classrooms.map((classroom) => (
                <option key={classroom.id} value={classroom.id}>
                  {classroom.name}
                </option>
              ))}
            </select>
          </label>
          <label className="field">
            <span>Student name</span>
            <input
              value={studentName}
              onChange={(event) => {
                setStudentName(event.target.value);
                setError('');
              }}
              placeholder="e.g. Riya Nair"
              autoFocus
            />
          </label>
          {error && (
            <p className="form-error" role="alert">
              {error}
            </p>
          )}
          <p className="tiny-print">
            This is a demo roster. The student can submit from the student view in this same browser.
          </p>
        </form>
      )}
    </Modal>
  );
}

interface AssignTestModalProps {
  open: boolean;
  onClose: () => void;
  presetClassId?: string;
  presetMaterialId?: string;
}

export function AssignTestModal({
  open,
  onClose,
  presetClassId,
  presetMaterialId,
}: AssignTestModalProps) {
  const store = useStore();
  const toast = useToast();
  const formId = useId();
  const [classroomId, setClassroomId] = useState(presetClassId ?? '');
  const [materialId, setMaterialId] = useState(presetMaterialId ?? '');
  const [title, setTitle] = useState('');
  const [instructions, setInstructions] = useState('');
  const [error, setError] = useState('');

  useEffect(() => {
    if (open) {
      setClassroomId(presetClassId ?? store.classrooms[0]?.id ?? '');
      setMaterialId(presetMaterialId ?? store.materials[0]?.id ?? '');
      setTitle('');
      setInstructions('');
      setError('');
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, presetClassId, presetMaterialId]);

  const material = store.materials.find((candidate) => candidate.id === materialId);
  const classroom = store.classrooms.find((candidate) => candidate.id === classroomId);
  const duplicate = store.assignments.some(
    (assignment) =>
      assignment.active &&
      assignment.classroomId === classroomId &&
      assignment.materialId === materialId,
  );

  function submit(event: React.FormEvent) {
    event.preventDefault();
    if (!classroomId || !materialId) {
      setError('Choose both a class and a chapter.');
      return;
    }
    if (duplicate) {
      setError('That chapter already has an active oral test in this class. Close the old one first.');
      return;
    }
    const assignment = assignMaterial(
      classroomId,
      materialId,
      title.trim() || `${material?.title ?? 'Oral check'} · oral check`,
      instructions,
    );
    if (!assignment) {
      setError('The assignment could not be created. Check the class and chapter, then try again.');
      return;
    }
    toast(`Assigned to ${classroom?.name ?? 'the class'}. It appears on the student home now.`);
    onClose();
  }

  return (
    <Modal
      open={open}
      onClose={onClose}
      eyebrow="New assignment"
      title="Assign an oral test"
      footer={
        <>
          <button type="button" className="button button-secondary" onClick={onClose}>
            Cancel
          </button>
          <button type="submit" form={formId} className="button button-primary">
            <Plus size={17} /> Assign now
          </button>
        </>
      }
    >
      {store.classrooms.length === 0 || store.materials.length === 0 ? (
        <div className="form-empty">
          <p>You need a class and a chapter before assigning an oral test.</p>
        </div>
      ) : (
        <form id={formId} onSubmit={submit} className="form-stack">
          <div className="field-row">
            <label className="field">
              <span>Class</span>
              <select value={classroomId} onChange={(event) => setClassroomId(event.target.value)}>
                {store.classrooms.map((classroomOption) => (
                  <option key={classroomOption.id} value={classroomOption.id}>
                    {classroomOption.name}
                  </option>
                ))}
              </select>
            </label>
            <label className="field">
              <span>Chapter</span>
              <select value={materialId} onChange={(event) => setMaterialId(event.target.value)}>
                {store.materials.map((materialOption) => (
                  <option key={materialOption.id} value={materialOption.id}>
                    {materialOption.title}
                  </option>
                ))}
              </select>
            </label>
          </div>
          <div className="assignment-preview-line">
            <span>
              {material?.classLevel} · {material?.subject}
            </span>
            <span>{material?.questions.length ?? 0} questions</span>
            <span>{(material?.questions.length ?? 0) * 10} marks</span>
          </div>
          <label className="field">
            <span>Test title (optional)</span>
            <input
              value={title}
              onChange={(event) => setTitle(event.target.value)}
              placeholder={material ? `${material.title} · oral check` : 'Oral check'}
            />
          </label>
          <label className="field">
            <span>Note to students (optional)</span>
            <textarea
              value={instructions}
              onChange={(event) => setInstructions(event.target.value)}
              rows={3}
              placeholder="Answer in your own words. Take your time; a hint is always available."
            />
          </label>
          {duplicate && (
            <p className="form-warning">
              This chapter is already active in {classroom?.name ?? 'that class'}. You can close the
              existing test from the overview.
            </p>
          )}
          {error && (
            <p className="form-error" role="alert">
              {error}
            </p>
          )}
          <p className="tiny-print">
            This assigns instantly, no real notification. The student and teacher are two views of
            this browser.
          </p>
        </form>
      )}
    </Modal>
  );
}
