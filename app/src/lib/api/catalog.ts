import { api, withAudioToken } from './client';
import type {
  ApiChapterDetail,
  ApiChapterStudy,
  ApiHome,
  ApiMaterialExtraction,
  ApiMaterialImport,
  ApiMaterialImportInput,
  ApiMaterialLimits,
} from './types';

export function homeRequest() {
  return api<ApiHome>('/api/home');
}

export function chapterRequest(chapterId: string) {
  return api<ApiChapterDetail>(`/api/chapters/${encodeURIComponent(chapterId)}`);
}

export function studyRequest(chapterId: string) {
  return api<ApiChapterStudy>(`/api/chapters/${encodeURIComponent(chapterId)}/study`);
}

export function ttsUrl(text: string, language = 'en'): string {
  const params = new URLSearchParams({ text, language });
  return withAudioToken(`/api/voice/tts?${params.toString()}`) ?? '';
}

export function materialLimitsRequest() {
  return api<ApiMaterialLimits>('/api/materials/limits');
}

export function extractMaterialRequest(input: {
  text?: string;
  title?: string;
  files?: File[];
}) {
  const form = new FormData();
  if (input.text?.trim()) form.append('text', input.text);
  if (input.title?.trim()) form.append('title', input.title);
  for (const file of input.files ?? []) form.append('files', file);
  return api<ApiMaterialExtraction>('/api/materials/extract', {
    method: 'POST',
    body: form,
  });
}

export function importMaterialRequest(input: ApiMaterialImportInput) {
  return api<ApiMaterialImport>('/api/materials/import', {
    method: 'POST',
    body: JSON.stringify(input),
  });
}
