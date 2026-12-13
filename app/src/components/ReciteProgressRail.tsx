/** Numbered node rail under the recitation top bar (L2/SR2). */
export function ReciteProgressRail({
  currentNumber,
  total,
  index,
  progressPercent,
  label,
}: {
  currentNumber: number;
  total: number;
  index: number;
  progressPercent: number;
  label: string;
}) {
  return (
    <div className="exam-progress-shell">
      <div
        className="exam-progress-bar"
        role="progressbar"
        aria-valuemin={0}
        aria-valuemax={total}
        aria-valuenow={currentNumber}
        aria-label={label}
      >
        <span style={{ width: `${progressPercent}%` }} />
      </div>
      <div className="exam-progress-meta">
        <strong>{label}</strong>
        <div className="progress-dots" aria-hidden="true">
          {Array.from({ length: total }, (_, dot) => (
            <span key={dot} className={`progress-dot ${dot < index ? 'is-done' : ''} ${dot === index ? 'is-current' : ''}`}>
              {dot + 1}
            </span>
          ))}
        </div>
      </div>
    </div>
  );
}
