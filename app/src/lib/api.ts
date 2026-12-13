/**
 * Public API surface.
 *
 * The implementation lives in `lib/api/`: `client.ts` is the fetch and token
 * boundary, `types.ts` holds the wire shapes, and the other modules group
 * endpoints by the page that owns them. Re-exporting here keeps the imports
 * stable while the internals stay small enough to test.
 */
export * from './api/cache';
export * from './api/client';
export * from './api/types';
export * from './api/auth';
export * from './api/catalog';
export * from './api/sessions';
export * from './api/review';
export * from './api/teacher';
export * from './api/classrooms';
