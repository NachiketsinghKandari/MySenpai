interface TaraAvatarProps {
  size?: 'small' | 'medium' | 'large';
  speaking?: boolean;
  className?: string;
}

export function TaraAvatar({ size = 'medium', speaking = false, className = '' }: TaraAvatarProps) {
  return (
    <span
      className={`tara-avatar tara-${size} ${speaking ? 'is-speaking' : ''} ${className}`}
      aria-hidden="true"
    >
      <span className="tara-hair" />
      <span className="tara-face">
        <span className="tara-eye" />
        <span className="tara-eye" />
        <span className="tara-smile" />
      </span>
      <span className="tara-mic">🎙️</span>
    </span>
  );
}
