import { describe, expect, it } from 'vitest';
import { isLocalHost, resolveApiBase } from '../lib/runtimeConfig';

describe('resolveApiBase', () => {
  it('uses a configured origin and strips a trailing slash', () => {
    expect(resolveApiBase('https://api.example.com/', 'demo.vercel.app')).toEqual({
      base: 'https://api.example.com',
      missing: false,
    });
  });

  it('treats an empty value as a deliberate same-origin build', () => {
    expect(resolveApiBase('', 'demo.vercel.app')).toEqual({ base: '', missing: false });
  });

  it('keeps the local API default on localhost', () => {
    expect(resolveApiBase(undefined, 'localhost')).toEqual({
      base: 'http://127.0.0.1:8010',
      missing: false,
    });
  });

  it('reports a missing origin on a deployed host', () => {
    expect(resolveApiBase(undefined, 'mysenpai.vercel.app')).toEqual({
      base: '',
      missing: true,
    });
  });

  it('does not treat a LAN address as local', () => {
    expect(isLocalHost('192.168.1.24')).toBe(false);
    expect(isLocalHost('macbook.local')).toBe(true);
  });
});
