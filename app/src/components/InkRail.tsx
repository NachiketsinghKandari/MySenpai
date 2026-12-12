export type InkRailState = 'complete' | 'partial' | 'current' | 'unasked';

export interface InkRailItem {
  number: number;
  state: InkRailState;
}

export function InkRail({
  items,
  label = 'Question progress',
}: {
  items: InkRailItem[];
  label?: string;
}) {
  return (
    <ol className="ink-rail" aria-label={label}>
      {items.map((item) => (
        <li
          key={item.number}
          className={`ink-node is-${item.state}`}
          aria-current={item.state === 'current' ? 'step' : undefined}
        >
          {item.number}
        </li>
      ))}
    </ol>
  );
}
