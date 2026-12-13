import type { AnswerLanguage } from '../languages';

/** Shared wire types for the MySenpai API. */
export type PrimaryLanguage = AnswerLanguage;
export type SessionStatus = 'active' | 'completed';
export type VoiceProvider = 'sarvam' | 'browser';
export type SttProvider = 'sarvam' | 'deepgram' | 'browser';

export interface ApiUser {
  id: string;
  name: string;
  email: string;
  role: 'student' | 'teacher';
  avatar_tone: string;
  class_level: string | null;
  primary_language: PrimaryLanguage | null;
  streak_weeks: number;
  this_week_days: number;
  xp: number;
}

export interface AuthResult {
  access_token: string;
  token_type: string;
  expires_in: number;
  user: ApiUser;
}

export interface ApiClassroom {
  id: string;
  name: string;
  class_level: string;
  subject: string;
  join_code: string;
  teacher_id: string;
}

export interface ApiMyClass {
  id: string;
  name: string;
  class_level: string;
  subject: string;
  teacher_name: string;
}

export interface ApiJoinResult {
  classroom: ApiMyClass;
  already_member: boolean;
}

export interface ApiInvite {
  join_code: string;
  invite_path: string | null;
  invite_expires_at: string | null;
}

export interface ApiTeacherChapter {
  id: string;
  title: string;
  subject_id: string;
  question_count: number;
  owned: boolean;
  assignment_count: number;
  recital_count: number;
}

export interface ApiTeacherChapterQuestion {
  id: string;
  number: number;
  kind: string;
  prompt: string;
  answer: string;
  key_points: string[];
  comparison: ApiComparison | null;
}

export interface ApiTeacherQuestionUpdate {
  prompt: string;
  answer: string;
  key_points: string[];
  comparison: ApiComparison | null;
}

export interface ApiEditProposal {
  proposal: ApiTeacherQuestionUpdate;
  override_required: boolean;
  unsupported_sentences: string[];
  base_fingerprint: string;
  would_clear_traps: boolean;
}

export interface ApiTeacherChapterDetail {
  id: string;
  title: string;
  summary: string;
  class_level: string;
  language: string;
  subject_id: string;
  subject_name: string;
  question_count: number;
  can_edit: boolean;
  questions: ApiTeacherChapterQuestion[];
  textbook_text?: string;
  content_kind?: string;
  glossary?: ApiGlossaryPair[];
}

export interface ApiSubject {
  id: string;
  name: string;
  code: string;
  class_level: string;
  is_language: boolean;
  configurable: boolean;
}

export interface ApiQuestion {
  id: string;
  number: number;
  kind: string;
  prompt: string;
  prompt_hi: string | null;
  prompt_hinglish: string | null;
  prompt_mr: string | null;
  follow_up: string | null;
}

export interface ApiChapter {
  id: string;
  title: string;
  summary: string;
  language: string;
  emoji: string;
  class_level: string;
  subject_id: string;
  ncert_ref: string | null;
  question_count: number;
  /** Null on library chapters nobody owns as teacher. */
  teacher_id: string | null;
}

export interface ApiAssignment {
  id: string;
  classroom_id: string;
  chapter_id: string;
  title: string;
  instructions: string;
  active: boolean;
  due_at: string | null;
}

export interface ApiProgressChunk {
  label: string;
  text: string;
  state: 'correct' | 'assisted' | 'practiced' | 'near' | 'wrong' | 'missing';
}

export interface ApiProgress {
  question_id: string;
  stage: 'ask' | 'collect' | 'confirm' | 'retell' | 'followup' | 'complete';
  attempts: number;
  landed: string[];
  missing: string[];
  chunks?: ApiProgressChunk[];
  complete: boolean;
}

export interface ApiAudioSegment {
  id: string | null;
  status: string;
  duration_ms: number | null;
  byte_size: number | null;
  content_type: string;
  track: string;
  question_id: string | null;
  question_number: number | null;
  label: string | null;
  url: string | null;
}

export interface ApiSession {
  session_id: string;
  status: SessionStatus;
  chapter: ApiChapter;
  language: string;
  current_question_index: number;
  progress: ApiProgress[];
  summary: RecitationSummary | null;
  xp_earned: number;
  audio: ApiAudioSegment | null;
  audio_segments: ApiAudioSegment[];
  started_at: string;
  completed_at: string | null;
}

/** Personal bests carried on the session summary; prior values are null on a first run. */
export interface ApiSessionRecords {
  duration_seconds: number;
  is_fastest: boolean;
  previous_fastest_seconds: number | null;
  points_exact: number;
  is_most_exact: boolean;
  previous_most_exact: number | null;
}

export interface RecitationSummary {
  headline: string;
  completed_questions: number;
  total_questions: number;
  strengths: string[];
  grow: string[];
  next_step: string;
  questions: Array<{
    question_id: string;
    prompt: string;
    landed: string[];
    missing: string[];
    chunks?: ApiProgressChunk[];
    complete: boolean;
    follow_up: string | null;
  }>;
  records?: ApiSessionRecords | null;
}

export interface TeacherSessionSummary {
  session_id: string;
  student_id: string;
  student_name: string;
  student_avatar_tone: string;
  classroom_id: string | null;
  classroom_name: string | null;
  /** Null on a mixed-review session: list metadata only, never a detail link. */
  chapter_id: string | null;
  chapter_title: string;
  status: SessionStatus;
  started_at: string;
  completed_at: string | null;
  completed_questions: number;
  total_questions: number;
  headline: string | null;
  xp_earned: number;
  turn_count: number;
  audio_segments: number;
  has_audio: boolean;
  duration_ms: number;
}

export interface TeacherClassCard {
  id: string;
  name: string;
  class_level: string;
  subject: string;
  join_code: string;
  invite_path: string | null;
  invite_expires_at: string | null;
  student_count: number;
  active_assignments: number;
  sessions_total: number;
  last_activity: string | null;
  latest_session_id: string | null;
}

export interface TeacherStudentCard {
  id: string;
  name: string;
  avatar_tone: string;
  class_id: string;
  class_name: string;
  class_level: string;
  streak_weeks: number;
  xp: number;
  sessions_total: number;
  last_session_at: string | null;
  last_session_id: string | null;
  last_session_status: SessionStatus | null;
  completed_questions: number;
  total_questions: number;
  has_audio: boolean;
}

export interface TeacherRosterStudent {
  id: string;
  name: string;
  email: string;
  avatar_tone: string;
  class_level: string | null;
  streak_weeks: number;
  xp: number;
  sessions_total: number;
  last_session_at: string | null;
  last_session_id: string | null;
  last_session_status: SessionStatus | null;
  completed_questions: number;
  total_questions: number;
  headline: string | null;
  has_audio: boolean;
}

export interface TeacherAssignmentSummary {
  id: string;
  title: string;
  chapter_id: string;
  chapter_title: string;
  active: boolean;
  due_at: string | null;
  submitted_students: number;
  student_count: number;
}

export interface TeacherClassDetail {
  classroom: TeacherClassCard;
  students: TeacherRosterStudent[];
  assignments: TeacherAssignmentSummary[];
  recent_sessions: TeacherSessionSummary[];
}

export interface TeacherStudentChapter {
  chapter_id: string;
  chapter_title: string;
  session_id: string;
  question_count: number;
  completed_questions: number;
  started_at: string;
  completed_at: string | null;
  headline: string | null;
  landed: string[];
  grow: string[];
}

export interface TeacherStudentDetail {
  student: ApiUser;
  classroom: ApiClassroom | null;
  sessions_total: number;
  sessions_completed: number;
  last_active: string | null;
  latest_session_id: string | null;
  /** Questions whose spaced-review date has passed, across every chapter. */
  review_due_count: number;
  chapters: TeacherStudentChapter[];
  sessions: TeacherSessionSummary[];
}

export interface TeacherTurn {
  id: string;
  speaker: 'student' | 'assistant' | 'system';
  kind: string;
  text: string;
  question_id: string | null;
  question: string | null;
  at: string | null;
  elapsed_s: number | null;
  pause_before_ms: number | null;
}

export interface TeacherQuestionState {
  question_id: string;
  number: number;
  prompt: string;
  complete: boolean;
  attempts: number;
  landed: string[];
  missing: string[];
}

export interface TeacherAudio {
  id: string;
  duration_ms: number;
  byte_size: number;
  content_type: string;
  track: string;
  question_number: number | null;
  label: string | null;
  created_at: string | null;
  url: string;
}

export interface TeacherSessionDetail {
  session: TeacherSessionSummary;
  summary: RecitationSummary | null;
  progress: TeacherQuestionState[];
  turns: TeacherTurn[];
  audio: TeacherAudio[];
  transcript_available: boolean;
}

export interface TeacherOverview {
  teacher: ApiUser;
  classes: TeacherClassCard[];
  students: TeacherStudentCard[];
  student_count: number;
  sessions_this_week: number;
  recent_sessions: TeacherSessionSummary[];
}

export interface ApiHomeRecentSession {
  session_id: string;
  status: SessionStatus;
  chapter: ApiChapter;
  summary: RecitationSummary | null;
  xp_earned: number;
  started_at: string;
  completed_at: string | null;
}

/** The spaced-review due summary; language is empty when nothing is due. */
export interface ApiReviewDue {
  due_count: number;
  language: string;
  /** Days since the oldest due question passed its date; 0 when none. */
  overdue_days: number;
}

/** The reserved wire id of the synthesized chapter a review session reports as. */
export const REVIEW_CHAPTER_ID = 'review';

export interface ApiHome {
  user: ApiUser;
  classroom: ApiClassroom | null;
  classrooms: ApiMyClass[];
  subjects: ApiSubject[];
  focus: ApiHomeChapter | null;
  chapters: ApiHomeChapter[];
  recent_sessions: ApiHomeRecentSession[];
  review: ApiReviewDue | null;
}

export interface ApiHomeChapter {
  chapter: ApiChapter;
  subject: ApiSubject;
  assignment: ApiAssignment | null;
  active_session_id: string | null;
}

export interface ApiComparisonSide {
  label: string;
  points: string[];
}

export interface ApiComparison {
  left: ApiComparisonSide;
  right: ApiComparisonSide;
}

export interface ApiExtractedQuestion {
  question: string;
  answer: string;
  key_points: string[];
  required_words?: string[];
  /** The question as printed on the page. Empty when the page has none. */
  source_question?: string;
  /** The answer as printed on the page. */
  source_answer?: string;
  /** True when the extraction is unsure of the wording. */
  needs_review?: boolean;
  comparison?: ApiComparison | null;
  kind?: string;
  accepts?: string[];
  source_key_points?: string[];
  source_required_words?: string[];
  page_index?: number;
}

export interface ApiMaterialImage {
  object_key: string;
  content_type: string;
  byte_size: number;
  original_name: string;
  page_index?: number;
  page_kind?: string;
  discarded?: boolean;
}

export interface ApiGlossaryPair {
  word: string;
  meaning: string;
}

export interface ApiRecitationUnit {
  label: string;
  lines: string[];
}

export interface ApiPageSegregation {
  page_index: number;
  kind: string;
  suggested_discard: boolean;
  chapter_key: string;
}

export interface ApiChapterGroup {
  key: string;
  page_indexes: number[];
  is_primary: boolean;
}

export interface ApiMaterialExtraction {
  title: string;
  questions: ApiExtractedQuestion[];
  source_chars: number;
  upload_id: string;
  images: ApiMaterialImage[];
  textbook_text?: string;
  content_kind?: string;
  glossary?: ApiGlossaryPair[];
  units?: ApiRecitationUnit[];
  pages?: ApiPageSegregation[];
  chapters?: ApiChapterGroup[];
  curveball?: ApiExtractedQuestion[];
}

export interface ApiMaterialImport {
  chapter_id: string;
  title: string;
  question_count: number;
  image_count: number;
  language: string;
  warning: string;
  unit_count?: number;
  curveball_count?: number;
}

export interface ApiMaterialImportInput {
  title: string;
  class_level: string;
  subject_id: string;
  chapter_id?: string;
  section_modes?: Record<string, string>;
  upload_id?: string;
  questions: ApiExtractedQuestion[];
  textbook_text?: string;
  content_kind?: string;
  glossary?: ApiGlossaryPair[];
  units?: ApiRecitationUnit[];
  discarded_page_indexes?: number[];
  curveball?: ApiExtractedQuestion[];
}

export interface ApiSpeechResult {
  chapter_id: string;
  title: string;
  part_count: number;
}

export interface ApiNarration {
  chapter_id: string;
  title: string;
  paragraphs: string[];
}

export interface ApiChapterSubmission {
  id: string;
  chapter_id: string;
  status: string;
  student_name: string;
  question_count: number;
}

/** One submission with its full content, for the teacher's review step. */
export interface ApiChapterSubmissionDetail extends ApiChapterSubmission {
  title: string;
  textbook_text: string;
  content_kind: string;
  questions: ApiExtractedQuestion[];
  curveball: ApiExtractedQuestion[];
  units: ApiRecitationUnit[];
  glossary: ApiGlossaryPair[];
}

export interface ApiExtractJob {
  job_id: string;
  upload_id: string;
  status: string;
}

export interface ApiExtractJobStatus {
  job_id: string;
  upload_id: string;
  status: string;
  stage: string;
  error: string;
  result: ApiMaterialExtraction | null;
}

export interface ApiMaterialLimits {
  max_pages: number;
}

export interface ApiChapterDetail {
  chapter: ApiChapter;
  subject: ApiSubject;
  questions: ApiQuestion[];
  assignment: ApiAssignment | null;
}

export interface ApiStudyQuestion {
  id: string;
  number: number;
  prompt: string;
  prompt_hi: string | null;
  prompt_hinglish: string | null;
  prompt_mr: string | null;
  answer: string;
  points: string[];
}

export interface ApiChapterStudy {
  chapter: ApiChapter;
  subject: ApiSubject;
  questions: ApiStudyQuestion[];
  assignment: ApiAssignment | null;
}

export interface ApiSessionCreated {
  session_id: string;
  chapter: ApiChapter;
  question: ApiQuestion;
  progress: ApiProgress;
  language: string;
  voice_provider: VoiceProvider;
  stt_provider: SttProvider;
}

export interface RegisterInput {
  name: string;
  email: string;
  password: string;
  role: 'student' | 'teacher';
  class_level?: string | null;
  primary_language?: PrimaryLanguage | null;
}
