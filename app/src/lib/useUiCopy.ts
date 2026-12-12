import { useAuth } from './auth';
import { uiCopyFor, type UiCopy } from './navigation';

/** The navigation copy for the signed-in student's app language. */
export function useUiCopy(): UiCopy {
  const { user } = useAuth();
  return uiCopyFor(user?.primary_language);
}
