import type { Assignment } from '../types';
import { getStore } from './store';

export function getAssignment(assignmentId: string | null | undefined): Assignment | undefined {
  if (!assignmentId) return undefined;
  return getStore().assignments.find((assignment) => assignment.id === assignmentId);
}
