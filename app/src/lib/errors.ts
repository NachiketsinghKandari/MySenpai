const NETWORK_ERROR =
  /failed to fetch|networkerror|network error|load failed|fetch failed|connection refused/i;

export function messageOf(error: unknown, fallback: string): string {
  if (error instanceof Error && error.message) {
    if (NETWORK_ERROR.test(error.message)) {
      return 'Check your connection and try again.';
    }
    return error.message;
  }
  return fallback;
}
