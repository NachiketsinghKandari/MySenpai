export type ExamLanguage = 'en' | 'hi' | 'hinglish';
export type AnswerLanguage = ExamLanguage | 'mr' | 'kn';

export interface LocalizedText {
  en: string;
  hi: string;
  hinglish: string;
}

export interface KeyPoint {
  id: string;
  label: string;
  accepts: string[];
  weight: number;
}

export interface Trap {
  id: string;
  wrongClaim: string;
  accepts: string[];
  correction: string;
}

export type QuestionType = 'definition' | 'explain' | 'cloze' | 'cause-effect';

export interface Question {
  id: string;
  number: number;
  type: QuestionType;
  prompt: LocalizedText;
  hint: LocalizedText;
  expectedAnswer: string;
  keyPoints: KeyPoint[];
  traps: Trap[];
  followUp?: LocalizedText;
}

export interface Material {
  id: string;
  title: string;
  chapter: string;
  subject: string;
  classLevel: string;
  emoji: string;
  summary: string;
  notes: string;
  taraNotes: string[];
  questions: Question[];
  source: 'seed' | 'upload';
  createdAt: string;
}

export interface Student {
  id: string;
  name: string;
  classroomId: string;
  avatarTone: string;
}

export interface Classroom {
  id: string;
  name: string;
  className: string;
  subject: string;
  joinCode: string;
  studentIds: string[];
  teacherName: string;
}

export interface Assignment {
  id: string;
  classroomId: string;
  materialId: string;
  title: string;
  instructions: string;
  createdAt: string;
  dueAt?: string;
  active: boolean;
}

export type Verdict = 'correct' | 'partial' | 'incorrect';

export interface AnswerRecord {
  questionId: string;
  transcript: string;
  score: number;
  maxScore: number;
  verdict: Verdict;
  landedPointIds: string[];
  missedPointIds: string[];
  trapIds: string[];
  feedback: string;
  correction?: string;
  skipped: boolean;
  hintShown: boolean;
  confidence?: number;
  followUpAnswer?: string;
  answeredAt: string;
}

export interface Attempt {
  id: string;
  studentId: string;
  materialId: string;
  assignmentId?: string | null;
  status: 'active' | 'completed';
  startedAt: string;
  completedAt?: string;
  answers: AnswerRecord[];
  questionIds: string[];
  currentIndex: number;
  language: ExamLanguage;
  answerLanguage: AnswerLanguage;
  score: number;
  total: number;
}

export interface Profile {
  studentId: string;
  teacherName: string;
  streak: number;
  xp: number;
  autoListen: boolean;
  voiceRate: number;
}

export interface OralBuddyStore {
  version: 1;
  materials: Material[];
  attempts: Attempt[];
  classrooms: Classroom[];
  assignments: Assignment[];
  students: Student[];
  profile: Profile;
}
