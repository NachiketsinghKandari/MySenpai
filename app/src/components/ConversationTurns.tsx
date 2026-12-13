export interface ConversationTurn {
  role: 'assistant' | 'student';
  text: string;
}

/**
 * The one conversation log: the page column and the transcript sheet render
 * the same turns, so a turn can never look different in the two places.
 */
export function ConversationTurns({
  turns,
  studentName,
  tutorName,
  emptyText,
  keyPrefix = '',
}: {
  turns: ConversationTurn[];
  studentName: string;
  tutorName: string;
  emptyText: string;
  keyPrefix?: string;
}) {
  if (!turns.length) return <p className="muted">{emptyText}</p>;
  return (
    <>
      {turns.map((turn, turnIndex) => (
        <div
          key={`${keyPrefix}${turn.role}-${turnIndex}`}
          className={`recite-turn ${turn.role === 'student' ? 'is-student' : 'is-tutor'}`}
        >
          <span>{turn.role === 'student' ? studentName : tutorName}</span>
          <p>{turn.text}</p>
        </div>
      ))}
    </>
  );
}
