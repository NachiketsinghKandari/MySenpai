import { Mic } from 'lucide-react';

interface TaraAvatarProps {
  size?: 'small' | 'medium' | 'large';
  speaking?: boolean;
  className?: string;
}

const ICON_SIZE = { small: 22, medium: 30, large: 56 } as const;

/**
 * Tara is a voice, not a face. The mark is a jade seal with a mic, so the
 * tutor reads as a person on the other end of a call rather than a mascot.
 */
export function TaraAvatar({ size = 'medium', speaking = false, className = '' }: TaraAvatarProps) {
  return (
    <span
      className={`tara-avatar tara-${size} ${speaking ? 'is-speaking' : ''} ${className}`}
      aria-hidden="true"
    >
      <Mic size={ICON_SIZE[size]} strokeWidth={1.8} />
    </span>
  );
}
