import { cached, chapterCacheKey, HOME_CACHE_KEY, studyCacheKey } from './cache';
import { api, withAudioToken } from './client';
import type {
  ApiChapterDetail,
  ApiChapterStudy,
  ApiChapterSubmission,
  ApiExtractJob,
  ApiExtractJobStatus,
  ApiHome,
  ApiMaterialExtraction,
  ApiMaterialImport,
  ApiMaterialImportInput,
  ApiMaterialLimits,
  ApiNarration,
  ApiSpeechResult,
} from './types';

export function homeRequest() {
  return cached(
    HOME_CACHE_KEY,
    () => api<ApiHome>('/api/home'),
    30_000,
  );
}

export function chapterRequest(chapterId: string) {
  return cached(chapterCacheKey(chapterId), () =>
    api<ApiChapterDetail>(`/api/chapters/${encodeURIComponent(chapterId)}`),
  );
}

export function studyRequest(chapterId: string) {
  return cached(studyCacheKey(chapterId), () =>
    api<ApiChapterStudy>(`/api/chapters/${encodeURIComponent(chapterId)}/study`),
  );
}

/** Warm the other chapter tab without surfacing a prefetch failure. */
export function prefetchChapter(chapterId: string): void {
  void chapterRequest(chapterId).catch(() => undefined);
}

export function prefetchStudy(chapterId: string): void {
  void studyRequest(chapterId).catch(() => undefined);
}

export function ttsUrl(text: string, language = 'en'): string {
  const params = new URLSearchParams({ text, language });
  return withAudioToken(`/api/voice/tts?${params.toString()}`) ?? '';
}

export function materialLimitsRequest() {
  return api<ApiMaterialLimits>('/api/materials/limits');
}

function materialForm(input: {
  text?: string;
  title?: string;
  subject_id?: string;
  files?: File[];
}) {
  const form = new FormData();
  if (input.text?.trim()) form.append('text', input.text);
  if (input.title?.trim()) form.append('title', input.title);
  if (input.subject_id?.trim()) form.append('subject_id', input.subject_id);
  for (const file of input.files ?? []) form.append('files', file);
  return form;
}

export function extractMaterialRequest(input: {
  text?: string;
  title?: string;
  subject_id?: string;
  files?: File[];
}) {
  return api<ApiMaterialExtraction>('/api/materials/extract', {
    method: 'POST',
    body: materialForm(input),
  });
}

export function extractJobRequest(input: {
  text?: string;
  title?: string;
  subject_id?: string;
  files?: File[];
}) {
  return api<ApiExtractJob>('/api/materials/extract-job', {
    method: 'POST',
    body: materialForm(input),
  });
}

export function extractJobStatusRequest(jobId: string) {
  return api<ApiExtractJobStatus>(
    `/api/materials/extract-jobs/${encodeURIComponent(jobId)}`,
  );
}

export function importMaterialRequest(input: ApiMaterialImportInput) {
  return api<ApiMaterialImport>('/api/materials/import', {
    method: 'POST',
    body: JSON.stringify(input),
  });
}

export function importSpeechRequest(input: {
  title: string;
  text: string;
  subject_id?: string;
  chapter_id?: string;
}) {
  return api<ApiSpeechResult>('/api/materials/import-speech', {
    method: 'POST',
    body: JSON.stringify(input),
  });
}

export function importSpeechPagesRequest(input: {
  title: string;
  subject_id?: string;
  chapter_id?: string;
  files: File[];
}) {
  const form = new FormData();
  form.append('title', input.title);
  if (input.subject_id?.trim()) form.append('subject_id', input.subject_id);
  if (input.chapter_id?.trim()) form.append('chapter_id', input.chapter_id);
  for (const file of input.files) form.append('files', file);
  return api<ApiSpeechResult>('/api/materials/import-speech-pages', {
    method: 'POST',
    body: form,
  });
}

export function narrationRequest(chapterId: string) {
  return api<ApiNarration>(
    `/api/materials/chapters/${encodeURIComponent(chapterId)}/narration`,
  );
}

export function createSubmissionRequest(
  chapterId: string,
  payload: ApiMaterialImportInput,
) {
  return api<ApiChapterSubmission>('/api/materials/submissions', {
    method: 'POST',
    body: JSON.stringify({ chapter_id: chapterId, payload }),
  });
}
