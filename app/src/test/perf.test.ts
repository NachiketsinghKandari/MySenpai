// @vitest-environment happy-dom
import { afterEach, describe, expect, it, vi } from 'vitest';
import {
  flushPerf,
  initPerf,
  perfSnapshot,
  recordApi,
  recordError,
  resetPerfForTests,
  sanitizeMessage,
  sanitizePath,
  startTtsTiming,
} from '../lib/perf';

afterEach(() => {
  resetPerfForTests();
});

function captureSender() {
  const sent: Array<{ url: string; body: string }> = [];
  initPerf({
    apiBase: '',
    appVersion: 'sha-test',
    observe: false,
    send: (url, body) => {
      sent.push({ url, body });
      return true;
    },
  });
  return sent;
}

describe('perf path sanitization', () => {
  it('keeps only the pathname', () => {
    expect(sanitizePath('/api/home?token=secret#section')).toBe('/api/home');
    expect(sanitizePath('https://api.example.com/api/home?text=answer')).toBe('/api/home');
    expect(sanitizePath('')).toBe('/');
  });

  it('strips query strings from error messages too', () => {
    expect(
      sanitizeMessage('failed https://api.example.com/api/home?token=secret-token'),
    ).toBe('failed https://api.example.com/api/home');
  });
});

describe('perf batching', () => {
  it('never sends a query string or token', () => {
    const sent = captureSender();
    recordApi({
      path: '/api/voice/tts?text=private-answer&token=secret-token',
      status: 200,
      durationMs: 812.4,
      requestId: 'req-1',
    });
    expect(flushPerf(true)).toBe(true);

    expect(sent).toHaveLength(1);
    expect(sent[0].url).toBe('/api/client-metrics');
    expect(sent[0].body).not.toContain('secret-token');
    expect(sent[0].body).not.toContain('private-answer');
    const payload = JSON.parse(sent[0].body);
    expect(payload.app_version).toBe('sha-test');
    expect(payload.samples[0]).toMatchObject({
      kind: 'api',
      name: '/api/voice/tts',
      status: 200,
      duration_ms: 812,
      request_id: 'req-1',
    });
  });

  it('sends every sample in batches of at most fifty', () => {
    const sent = captureSender();
    for (let index = 0; index < 60; index += 1) {
      recordApi({ path: '/api/home', status: 200, durationMs: index });
    }
    flushPerf(true);
    const batches = sent.map((item) => JSON.parse(item.body).samples as unknown[]);
    expect(batches.reduce((total, batch) => total + batch.length, 0)).toBe(60);
    expect(batches.every((batch) => batch.length <= 50)).toBe(true);
    expect(perfSnapshot()).toHaveLength(0);
  });

  it('records an uncaught error with the route and last request id', () => {
    const sent = captureSender();
    recordApi({ path: '/api/home', status: 200, durationMs: 12, requestId: 'req-9' });
    recordError(
      new Error('boom https://api.example.com/api/home?token=secret-token'),
      { route: '/learn/chp-nutrition?q=1' },
    );
    flushPerf(true);

    const samples = JSON.parse(sent[0].body).samples;
    const error = samples.find((sample: { kind: string }) => sample.kind === 'error');
    expect(error.name).toBe('Error');
    expect(error.request_id).toBe('req-9');
    expect(error.detail).toContain('/api/home');
    expect(error.detail).toContain('/learn/chp-nutrition');
    expect(error.detail).not.toContain('secret-token');
    expect(error.detail).not.toContain('?');
  });

  it('records the read-back lifecycle', () => {
    const sent = captureSender();
    const timing = startTtsTiming('learn.hear_answer');
    timing.playing();
    timing.ended();
    flushPerf(true);

    const samples = JSON.parse(sent[0].body).samples;
    expect(samples.map((sample: { detail: string }) => sample.detail)).toEqual([
      'playing',
      'ended',
    ]);
    expect(samples.every((sample: { kind: string }) => sample.kind === 'tts')).toBe(true);
  });

  it('flushes a below-threshold batch on the interval', () => {
    vi.useFakeTimers();
    try {
      const sent: Array<{ url: string; body: string }> = [];
      initPerf({
        apiBase: '',
        appVersion: 'sha-test',
        send: (url, body) => {
          sent.push({ url, body });
          return true;
        },
      });
      recordError(new Error('quiet page error'), { route: '/' });
      expect(sent).toHaveLength(0);

      vi.advanceTimersByTime(20_000);

      expect(sent).toHaveLength(1);
      expect(perfSnapshot()).toHaveLength(0);
    } finally {
      vi.useRealTimers();
    }
  });

  it('drops samples instead of growing without bound', () => {
    initPerf({
      apiBase: '',
      appVersion: 'sha-test',
      observe: false,
      send: () => false,
    });
    for (let index = 0; index < 250; index += 1) {
      recordApi({ path: '/api/home', status: 200, durationMs: index });
    }
    expect(perfSnapshot()).toHaveLength(200);
  });
});
